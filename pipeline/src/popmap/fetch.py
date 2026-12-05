"""Download a source's files into raw/<source-id>/ and record each one in the manifest.

Route order (ADR-0009): the official host first; if it cannot be reached or does not
serve the file, a byte-exact Internet Archive capture (`id_`) of the official URL.
Raw files are immutable: once recorded, a file is only ever re-verified, never replaced.
"""

import os
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import unquote

import httpx

from popmap.formats import FileFormat, sniff
from popmap.hashing import sha256_bytes, sha256_file
from popmap.http import FetchError, Sleep, get_with_retries, probe
from popmap.manifest import (
    MANIFEST_NAME,
    CheckOutcome,
    Manifest,
    MissingFile,
    OfficialCheck,
    RawFile,
    load_manifest,
    save_manifest,
)

ARCHIVE_ID_URL = "https://web.archive.org/web/{timestamp}id_/{url}"
_ARCHIVE_URL = re.compile(r"/web/(?P<timestamp>\d{14})id_/(?P<original>.+)$")

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class FileSpec:
    """One file a source publishes, and how to find it."""

    key: str
    official_url: str
    original_name: str
    local_stem: str
    expected_formats: frozenset[FileFormat]
    archive_timestamp: str | None  # a known capture of official_url; None if there is none
    local_name: str | None = None  # exact file name; default: local_stem + detected format

    def __post_init__(self) -> None:
        for name in (self.local_stem, self.local_name):
            if name is not None and (
                not name or "/" in name or "\\" in name or name in {".", ".."}
            ):
                raise ValueError(f"{self.key}: local file name must be a bare name, got {name!r}")


@dataclass(frozen=True)
class Outcome:
    key: str
    status: Literal["downloaded", "unchanged", "missing"]
    detail: str


class IntegrityError(RuntimeError):
    """Files on disk disagree with the manifest. Raw files must never change."""


@dataclass(frozen=True)
class _Got:
    data: bytes
    file_format: FileFormat
    final_url: str


@dataclass(frozen=True)
class _Failed:
    outcome: CheckOutcome
    detail: str


def _download(
    client: httpx.Client, url: str, expected: frozenset[FileFormat], sleep: Sleep
) -> _Got | _Failed:
    try:
        response = get_with_retries(client, url, sleep=sleep)
    except FetchError as exc:
        return _Failed("unreachable", str(exc))
    if response.status_code != httpx.codes.OK:
        return _Failed("http-error", f"HTTP {response.status_code}")
    data = response.content
    file_format = sniff(data)
    if file_format is None or file_format not in expected:
        found = file_format or "unrecognised content"
        return _Failed("invalid-content", f"got {found}; expected {', '.join(sorted(expected))}")
    return _Got(data, file_format, str(response.url))


def _archive_details(final_url: str, official_url: str) -> tuple[str | None, list[str]]:
    """Capture timestamp from the final archive URL, plus notes on anything unexpected."""
    match = _ARCHIVE_URL.search(final_url)
    if match is None:
        return None, [f"archive URL has no capture timestamp: {final_url}"]
    notes: list[str] = []
    served = unquote(match["original"]).split("://", 1)[-1]
    wanted = unquote(official_url).split("://", 1)[-1]
    if served != wanted:
        notes.append(f"archive served a capture of a different URL: {match['original']}")
    return match["timestamp"], notes


def _write_immutable(target: Path, data: bytes) -> None:
    partial = target.with_name(f"{target.name}.part")
    with partial.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    partial.replace(target)
    target.chmod(0o444)  # read-only: raw files are never edited


def _verify_recorded(folder: Path, record: RawFile) -> None:
    path = folder / record.path
    if not path.is_file():
        raise IntegrityError(f"{record.key}: {path} is in the manifest but missing on disk")
    if sha256_file(path) != record.sha256:
        raise IntegrityError(f"{record.key}: {path} no longer matches its recorded SHA-256")


def _untracked(folder: Path, spec: FileSpec) -> list[Path]:
    if spec.local_name is not None:
        return [folder / spec.local_name] if (folder / spec.local_name).exists() else []
    candidates = (folder / f"{spec.local_stem}.{ext}" for ext in sorted(spec.expected_formats))
    return [path for path in candidates if path.exists()]


def fetch_files(
    specs: Sequence[FileSpec],
    folder: Path,
    source_id: str,
    client: httpx.Client,
    *,
    delay: float = 2.0,
    sleep: Sleep = time.sleep,
    clock: Clock = utc_now,
) -> list[Outcome]:
    """Fetch every spec that is not already recorded; verify the ones that are."""
    folder.mkdir(parents=True, exist_ok=True)
    manifest: Manifest = load_manifest(folder, source_id)
    outcomes: list[Outcome] = []

    pending = [spec for spec in specs if manifest.get(spec.key) is None]
    host_ok, host_detail = probe(client, pending[0].official_url) if pending else (False, "")

    for spec in specs:
        recorded = manifest.get(spec.key)
        if recorded is not None:
            _verify_recorded(folder, recorded)
            outcomes.append(Outcome(spec.key, "unchanged", recorded.retrieval_route))
            continue
        if stray := _untracked(folder, spec):
            names = ", ".join(str(path) for path in stray)
            raise IntegrityError(f"{spec.key}: {names} exists but is not in {MANIFEST_NAME}")

        checked_at = clock()
        got: _Got | None = None
        route: Literal["official", "internet-archive"] = "official"
        archive_url: str | None = None
        archive_timestamp: str | None = None
        notes: list[str] = []

        if host_ok:
            result = _download(client, spec.official_url, spec.expected_formats, sleep)
            if isinstance(result, _Got):
                got = result
                check = OfficialCheck(checked_at=checked_at, outcome="ok")
            else:
                check = OfficialCheck(
                    checked_at=checked_at, outcome=result.outcome, detail=result.detail
                )
        else:
            check = OfficialCheck(checked_at=checked_at, outcome="unreachable", detail=host_detail)

        failure = f"official: {check.detail}"
        if got is None and spec.archive_timestamp is not None:
            requested = ARCHIVE_ID_URL.format(
                timestamp=spec.archive_timestamp, url=spec.official_url
            )
            result = _download(client, requested, spec.expected_formats, sleep)
            if isinstance(result, _Got):
                got, route, archive_url = result, "internet-archive", result.final_url
                archive_timestamp, notes = _archive_details(result.final_url, spec.official_url)
            else:
                failure += f"; archive: {result.detail}"
        elif got is None:
            failure += "; archive: no known capture"

        if got is None:
            gap = MissingFile(
                key=spec.key,
                original_name=spec.original_name,
                official_url=spec.official_url,
                checked_at=checked_at,
                reason=failure,
            )
            manifest = manifest.with_missing(gap)
            save_manifest(folder, manifest)
            outcomes.append(Outcome(spec.key, "missing", failure))
            continue

        name = spec.local_name or f"{spec.local_stem}.{got.file_format}"
        _write_immutable(folder / name, got.data)
        record = RawFile(
            key=spec.key,
            path=name,
            original_name=spec.original_name,
            file_format=got.file_format,
            official_url=spec.official_url,
            retrieval_route=route,
            archive_url=archive_url,
            archive_timestamp=archive_timestamp,
            retrieved_at=clock(),
            sha256=sha256_bytes(got.data),
            size_bytes=len(got.data),
            official_check=check,
            notes=notes,
        )
        manifest = manifest.with_file(record)
        save_manifest(folder, manifest)
        outcomes.append(Outcome(spec.key, "downloaded", f"{route} -> {name}"))
        sleep(delay)

    return outcomes
