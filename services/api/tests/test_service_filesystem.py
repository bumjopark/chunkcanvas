import os
import shutil
import subprocess
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

import httpx
import pytest

from app.config import REPO_ROOT, Settings
from app.sandbox import PARSER_ETC_FILES
from app.serve_isolated import command
from pdfs import text_pdf


def test_only_data_has_a_writable_host_mount(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", soffice=tmp_path / "disabled")
    with ExitStack() as files:
        argv = command(settings, 8452, files)
    writable = [argv[i + 1:i + 3] for i, arg in enumerate(argv) if arg == "--bind"]
    assert writable == [[str(tmp_path / "data"), "/srv/chunkcanvas/data"]]
    cleared = {argv[i + 1] for i, arg in enumerate(argv) if arg == "--unsetenv"}
    assert {"SSH_AUTH_SOCK", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"} <= cleared
    assert "--unshare-pid" in argv and "--unshare-user" in argv
    sources = [Path(argv[i + 1]) for i, value in enumerate(argv) if value == "--ro-bind"]
    assert all(not (REPO_ROOT / ".env").is_relative_to(source) for source in sources)
    assert "/srv/chunkcanvas/disabled-office" in argv


def test_reject_repository_as_data_root():
    with ExitStack() as files, pytest.raises(ValueError, match="too broad"):
        command(Settings(data_dir=REPO_ROOT), 8452, files)


@pytest.mark.skipif(not shutil.which("bwrap"), reason="requires the Linux service launcher")
def test_upload_after_atomic_system_file_updates(tmp_path):
    etc = tmp_path / "etc"
    etc.mkdir()
    models = tmp_path / "models"
    models.mkdir()
    for name in PARSER_ETC_FILES:
        shutil.copyfile(Path("/etc") / name, etc / name)

    # A short socket path avoids the Unix socket name limit in long checkout paths.
    with tempfile.TemporaryDirectory(prefix="cc-upload-") as data, ExitStack() as files:
        settings = Settings(data_dir=Path(data), soffice=tmp_path / "disabled",
                            models_dir=models, basic_samples=False)
        argv = command(settings, 0, files, parser_etc=etc)
        argv.extend(("--uds", "/srv/chunkcanvas/data/test.sock"))
        fds = [int(argv[i + 1]) for i, value in enumerate(argv) if value == "--file"]
        env = {**os.environ, "CC_PARSER_SANDBOX": "bwrap", "CC_BASIC_SAMPLES": "false",
               "CC_DEFAULT_PARSER": "pymupdf", "CC_ALLOWED_HOSTS": "localhost"}
        sock = Path(data) / "test.sock"
        with subprocess.Popen(argv, env=env, pass_fds=fds) as service:
            try:
                deadline = time.monotonic() + 25
                while not sock.exists():
                    assert service.poll() is None, "isolated API stopped during startup"
                    assert time.monotonic() < deadline, "isolated API did not start"
                    time.sleep(0.05)
                with httpx.Client(transport=httpx.HTTPTransport(uds=str(sock)), base_url="http://localhost",
                                  timeout=35) as client:
                    for refresh in (False, True):
                        if refresh:
                            # Package managers replace these paths while the API is still up.
                            for name in PARSER_ETC_FILES:
                                shutil.copyfile(etc / name, etc / "replacement")
                                os.replace(etc / "replacement", etc / name)
                        res = client.post("/api/documents", content=text_pdf(), headers={"X-Filename": "sample.pdf"})
                        assert res.status_code == 201, res.text
                        doc = res.json()
                        auth = {"Authorization": "Bearer " + doc["accessToken"]}
                        deadline = time.monotonic() + 45
                        while True:
                            status = client.get(f"/api/documents/{doc['id']}/status", headers=auth).json()["status"]
                            if status == "completed":
                                break
                            assert status != "failed" and time.monotonic() < deadline, status
                            time.sleep(0.1)
            finally:
                service.terminate()
