import io
import zipfile

from popmap.formats import sniff
from tests.fixtures import FAKE_HTML, FAKE_PDF, FAKE_XLS, fake_xlsx


def test_sniff_recognises_accepted_formats() -> None:
    assert sniff(FAKE_XLS) == "xls"
    assert sniff(fake_xlsx()) == "xlsx"
    assert sniff(FAKE_PDF) == "pdf"


def test_sniff_rejects_html_and_other_zips() -> None:
    assert sniff(FAKE_HTML) is None
    assert sniff(b"") is None
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("readme.txt", "not a workbook")
    assert sniff(buffer.getvalue()) is None
    assert sniff(b"PK\x03\x04 truncated") is None


def test_sniff_recognises_boundary_formats() -> None:
    shape = bytes.fromhex("0000270A") + bytes(96)
    assert sniff(shape) == "esri-shape"
    dbf = bytes([0x03]) + bytes(7) + (33).to_bytes(2, "little") + bytes(22) + bytes([0x0D])
    assert sniff(dbf) == "dbf"
    assert sniff(b'{"type": "FeatureCollection", "features": []}') == "json"
    assert sniff(b'<?xml version="1.0"?><metadata/>') == "xml"
    assert sniff(b'GEOGCS["GCS_WGS_1984"]') == "text"
    assert sniff(b"{not json") is None
    assert sniff(bytes.fromhex("0000270A")) is None  # too short for a shape header


def test_sniff_recognises_zipped_shapefiles() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("land.shp", b"fake")
        archive.writestr("land.dbf", b"fake")
    assert sniff(buffer.getvalue()) == "shapefile-zip"
    only_shp = io.BytesIO()
    with zipfile.ZipFile(only_shp, "w") as archive:
        archive.writestr("land.shp", b"fake")
    assert sniff(only_shp.getvalue()) is None
