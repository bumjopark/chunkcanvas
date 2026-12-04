from zipfile import ZipFile

from app import formats
from conftest import upload


def test_directory_limit_before_loading_members(tmp_path, monkeypatch):
    archive = tmp_path / "sheet.xlsx"
    with ZipFile(archive, "w") as out:
        out.writestr("xl/workbook.xml", "")
        out.writestr("xl/styles.xml", "")
    assert formats.detect(archive, archive.name).format == "xlsx"
    monkeypatch.setattr(formats, "MAX_ZIP_ENTRIES", 1)
    assert formats.detect(archive, archive.name).error == formats.DIRECTORY_LIMIT
    monkeypatch.setattr(formats, "MAX_ZIP_ENTRIES", 10)
    monkeypatch.setattr(formats, "MAX_ZIP_DIRECTORY", 10)
    assert formats.detect(archive, archive.name).error == formats.DIRECTORY_LIMIT


def test_incomplete_containers_return_document_error(client):
    for prefix in [formats.ZIP_MAGIC, formats.OLE_MAGIC]:
        result = upload(client, prefix, "partial.bin")
        assert result.status_code == 422
        assert result.json()["detail"]["code"] == "corrupt_file"


def test_worker_exit_returns_service_error_for_a_valid_file(client, monkeypatch, caplog):
    import sys
    from app import main
    from pdfs import text_pdf

    build_command = main.python_command
    for failed_module in ("app.inspect_format", "app.inspect_pdf"):
        def fail_selected(settings, module, args, writable):
            if module == failed_module:
                return [sys.executable, "-c", "raise SystemExit(23)"]
            return build_command(settings, module, args, writable)

        monkeypatch.setattr(main, "python_command", fail_selected)
        response = upload(client, text_pdf(), "valid.pdf")
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "inspection_unavailable"
        assert f"{failed_module} failed: exit 23" in caplog.text
