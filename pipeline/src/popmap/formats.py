"""Identify file formats from their bytes, never from file names or HTTP headers."""

import io
import zipfile
from typing import Literal

FileFormat = Literal["xls", "xlsx", "pdf"]

_OLE2_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")  # legacy Office container (.xls)
_ZIP_MAGIC = b"PK\x03\x04"
_PDF_MAGIC = b"%PDF-"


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
    return None
