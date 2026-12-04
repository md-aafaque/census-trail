"""The raw manifest: one record per downloaded file, kept next to the files.

Fields follow the private pipeline design and ADR-0009 (archive retrieval): every file
records where it officially lives, how we actually got it, when, and its checksum.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from popmap.formats import FileFormat

MANIFEST_NAME = "manifest.json"

RetrievalRoute = Literal["official", "internet-archive"]
CheckOutcome = Literal["ok", "unreachable", "http-error", "invalid-content"]


class OfficialCheck(BaseModel):
    """What happened when the official host was tried for this file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    checked_at: datetime
    outcome: CheckOutcome
    detail: str | None = None


class RawFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(description="Stable ID within the source, e.g. '18/spreadsheet'.")
    path: str = Field(description="POSIX path relative to the source's raw folder.")
    original_name: str
    file_format: FileFormat = Field(description="Detected from the bytes, not the name.")
    official_url: str
    retrieval_route: RetrievalRoute
    archive_url: str | None = None
    archive_timestamp: str | None = Field(default=None, pattern=r"^\d{14}$")
    retrieved_at: datetime
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(gt=0)
    official_check: OfficialCheck
    notes: list[str] = Field(default_factory=list)


class MissingFile(BaseModel):
    """A file we tried and failed to get. Kept so that gaps are visible, not silent."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str
    original_name: str
    official_url: str
    checked_at: datetime
    reason: str


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    source_id: str
    files: tuple[RawFile, ...] = ()
    missing: tuple[MissingFile, ...] = ()

    def get(self, key: str) -> RawFile | None:
        return next((record for record in self.files if record.key == key), None)

    def with_file(self, record: RawFile) -> "Manifest":
        if self.get(record.key) is not None:
            raise ValueError(f"{record.key} is already in the manifest; raw files never change")
        files = tuple(sorted((*self.files, record), key=lambda item: item.key))
        missing = tuple(item for item in self.missing if item.key != record.key)
        return self.model_copy(update={"files": files, "missing": missing})

    def with_missing(self, gap: MissingFile) -> "Manifest":
        others = [item for item in self.missing if item.key != gap.key]
        missing = tuple(sorted((*others, gap), key=lambda item: item.key))
        return self.model_copy(update={"missing": missing})


def load_manifest(folder: Path, source_id: str) -> Manifest:
    path = folder / MANIFEST_NAME
    if not path.exists():
        return Manifest(source_id=source_id)
    manifest = Manifest.model_validate_json(path.read_text(encoding="utf-8"))
    if manifest.source_id != source_id:
        raise ValueError(f"{path} belongs to {manifest.source_id}, not {source_id}")
    return manifest


def save_manifest(folder: Path, manifest: Manifest) -> None:
    """Write the manifest atomically, in a stable layout so that diffs stay readable."""
    text = json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
    temporary = folder / f"{MANIFEST_NAME}.tmp"
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    temporary.replace(folder / MANIFEST_NAME)
