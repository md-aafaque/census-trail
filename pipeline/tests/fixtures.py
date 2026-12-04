"""Obviously fake file bodies for tests. They are never real data and never ship."""

import io
import zipfile

FAKE_XLS = bytes.fromhex("D0CF11E0A1B11AE1") + b"FAKE-TEST-XLS" * 8
FAKE_PDF = b"%PDF-1.4\nFAKE-TEST-PDF\n%%EOF\n"
FAKE_HTML = b"<!doctype html><title>Wayback Machine</title>"


def fake_xlsx() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("xl/workbook.xml", "<workbook/>")
    return buffer.getvalue()
