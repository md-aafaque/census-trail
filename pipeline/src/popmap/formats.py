"""Identify file formats from their bytes, never from file names or HTTP headers."""

import io
import json
import zipfile
from typing import Literal

FileFormat = Literal[
    "xls", "xlsx", "pdf", "esri-shape", "dbf", "json", "xml", "text", "shapefile-zip"
]

_OLE2_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")  # legacy Office container (.xls)
_ZIP_MAGIC = b"PK\x03\x04"
_PDF_MAGIC = b"%PDF-"
_SHAPE_MAGIC = bytes.fromhex("0000270A")  # .shp and .shx main header (file code 9994)
_DBF_VERSIONS = frozenset({0x03, 0x30, 0x83, 0x8B, 0xF5})


def _is_dbf(data: bytes) -> bool:
    if len(data) < 33 or data[0] not in _DBF_VERSIONS:
        return False
    header_length = int.from_bytes(data[8:10], "little")
    return 33 <= header_length <= len(data) and data[header_length - 1] == 0x0D


def _text(data: bytes) -> str | None:
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def sniff(data: bytes) -> FileFormat | None:
    """Return the format of `data`, or None if it is none of the formats we accept.

    An archive's error page or a portal's HTML wrapper is rejected here, so it can
    never be saved as if it were the official file.
    """
    if data.startswith(_PDF_MAGIC):
        return "pdf"
    if data.startswith(_OLE2_MAGIC):
        return "xls"
    if data.startswith(_ZIP_MAGIC):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = set(archive.namelist())
        except zipfile.BadZipFile:
            return None
        if "[Content_Types].xml" in names and any(name.startswith("xl/") for name in names):
            return "xlsx"
        lowered = [name.lower() for name in names]
        if any(name.endswith(".shp") for name in lowered) and any(
            name.endswith(".dbf") for name in lowered
        ):
            return "shapefile-zip"
        return None
    if len(data) >= 100 and data.startswith(_SHAPE_MAGIC):
        return "esri-shape"
    if _is_dbf(data):
        return "dbf"
    text = _text(data)
    if text is None or not text.strip():
        return None
    stripped = text.lstrip()
    if stripped.startswith("<?xml"):
        return "xml"
    if stripped.startswith("<"):
        return None  # HTML (an error page or a portal wrapper), never a data file
    if stripped.startswith(("{", "[")):
        try:
            json.loads(text)
        except ValueError:
            return None
        return "json"
    return "text"
