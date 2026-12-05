import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from popmap.fetch import FileSpec, IntegrityError, fetch_files
from popmap.http import make_client
from tests.fixtures import FAKE_HTML, FAKE_PDF, FAKE_XLS

OFFICIAL = "https://official.example/catalog/1/download/2/01%20Fake%20File.xls"
PDF_URL = "https://official.example/catalog/1/download/3/01%20Fake%20File.pdf"
TS = "20250101000000"

SPECS = [
    FileSpec(
        key="01/spreadsheet",
        official_url=OFFICIAL,
        original_name="01 Fake File.xls",
        local_stem="01-fake",
        expected_formats=frozenset({"xls", "xlsx"}),
        archive_timestamp=TS,
    ),
    FileSpec(
        key="01/pdf",
        official_url=PDF_URL,
        original_name="01 Fake File.pdf",
        local_stem="01-fake",
        expected_formats=frozenset({"pdf"}),
        archive_timestamp=None,
    ),
]

Handler = Callable[[httpx.Request], httpx.Response]


def run(tmp_path: Path, handler: Handler) -> list[str]:
    with make_client(httpx.MockTransport(handler)) as client:
        outcomes = fetch_files(
            SPECS,
            tmp_path,
            "test-source",
            client,
            sleep=lambda _: None,
            clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        )
    return [f"{o.key}:{o.status}" for o in outcomes]


def official_down(archive_body: bytes) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "official.example":
            raise httpx.ConnectTimeout("timed out", request=request)
        assert request.url.host == "web.archive.org"
        return httpx.Response(200, content=archive_body)

    return handler


def test_falls_back_to_the_archive_and_records_provenance(tmp_path: Path) -> None:
    assert run(tmp_path, official_down(FAKE_XLS)) == ["01/spreadsheet:downloaded", "01/pdf:missing"]

    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    (record,) = manifest["files"]
    assert record["retrieval_route"] == "internet-archive"
    assert record["archive_timestamp"] == TS
    assert record["archive_url"] == f"https://web.archive.org/web/{TS}id_/{OFFICIAL}"
    assert record["official_check"]["outcome"] == "unreachable"
    assert record["file_format"] == "xls"
    assert record["size_bytes"] == len(FAKE_XLS)
    assert (tmp_path / "01-fake.xls").read_bytes() == FAKE_XLS
    (gap,) = manifest["missing"]
    assert gap["key"] == "01/pdf"
    assert "no known capture" in gap["reason"]


def test_prefers_the_official_host(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "official.example"
        return httpx.Response(
            200, content=FAKE_PDF if request.url.path.endswith(".pdf") else FAKE_XLS
        )

    assert run(tmp_path, handler) == ["01/spreadsheet:downloaded", "01/pdf:downloaded"]
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert {f["retrieval_route"] for f in manifest["files"]} == {"official"}
    assert manifest["missing"] == []


def test_rejects_an_html_page_instead_of_the_file(tmp_path: Path) -> None:
    assert run(tmp_path, official_down(FAKE_HTML))[0] == "01/spreadsheet:missing"
    assert not (tmp_path / "01-fake.xls").exists()
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert "unrecognised content" in manifest["missing"][1]["reason"]


def test_rerun_verifies_and_never_redownloads(tmp_path: Path) -> None:
    run(tmp_path, official_down(FAKE_XLS))

    def no_network(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith(".pdf"):
            raise httpx.ConnectTimeout("timed out", request=request)
        raise AssertionError(f"unexpected request {request.url}")

    assert run(tmp_path, no_network)[0] == "01/spreadsheet:unchanged"


def test_a_changed_raw_file_is_an_integrity_error(tmp_path: Path) -> None:
    run(tmp_path, official_down(FAKE_XLS))
    target = tmp_path / "01-fake.xls"
    target.chmod(0o644)
    target.write_bytes(FAKE_XLS + b"tampered")
    with pytest.raises(IntegrityError, match="no longer matches"):
        run(tmp_path, official_down(FAKE_XLS))


def test_an_unrecorded_file_is_an_integrity_error(tmp_path: Path) -> None:
    (tmp_path / "01-fake.xls").write_bytes(FAKE_XLS)
    with pytest.raises(IntegrityError, match=r"not in manifest\.json"):
        run(tmp_path, official_down(FAKE_XLS))


def test_exact_local_names_are_used_and_guarded(tmp_path: Path) -> None:
    named = FileSpec(
        key="evidence/readme",
        official_url="https://official.example/README.md",
        original_name="README.md",
        local_stem="repo-README",
        expected_formats=frozenset({"text"}),
        archive_timestamp=None,
        local_name="repo-README.md",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"# Fake readme for a test")

    with make_client(httpx.MockTransport(handler)) as client:
        outcomes = fetch_files([named], tmp_path, "test-source", client, sleep=lambda _: None)
    assert [o.status for o in outcomes] == ["downloaded"]
    assert (tmp_path / "repo-README.md").read_bytes() == b"# Fake readme for a test"

    for bad in ("../escape.md", "sub/dir.md", r"sub\dir.md", ".."):
        with pytest.raises(ValueError, match="bare name"):
            FileSpec("k", "https://x.example/f", "f", "stem", frozenset({"text"}), None, bad)
