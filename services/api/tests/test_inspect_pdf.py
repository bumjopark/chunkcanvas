from pathlib import Path

import pypdfium2 as pdfium
import pytest

from app.inspect_pdf import inspect
from conftest import upload
from pdfs import text_pdf


def test_damaged_page_upload_returns_corrupt_pdf(client, caplog):
    damaged = Path(__file__).with_name("fixtures") / "damaged-page.pdf"
    response = upload(client, damaged.read_bytes(), damaged.name)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "corrupt_pdf"
    assert "Upload inspector app.inspect_pdf failed" not in caplog.text


@pytest.mark.parametrize("step", ["import_pages", "save"])
def test_pdfium_error_truncating_document_preserves_original(tmp_path, monkeypatch, step):
    path = tmp_path / "long.pdf"
    original = text_pdf(pages=2)
    path.write_bytes(original)

    def fail(*args, **kwargs):
        raise pdfium.PdfiumError("PDFium could not process the document")

    monkeypatch.setattr(pdfium.PdfDocument, step, fail)
    result = inspect(str(path), keep_pages=1)
    assert result["ok"] is False
    assert result["code"] == "corrupt_pdf"
    assert path.read_bytes() == original


def test_filesystem_error_truncating_document_propagates(tmp_path, monkeypatch):
    path = tmp_path / "long.pdf"
    path.write_bytes(text_pdf(pages=2))

    def fail(*args, **kwargs):
        raise OSError("write failed")

    monkeypatch.setattr(pdfium.PdfDocument, "save", fail)
    with pytest.raises(OSError, match="write failed"):
        inspect(str(path), keep_pages=1)
