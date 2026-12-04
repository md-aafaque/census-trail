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
