"""One-shot runs (`pipeline --metadata-json`) always leave a log + status file."""

from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT / "Log"
META = json.dumps({"kind": "test"})


@pytest.fixture(autouse=True)
def _cleanup_logs():
    before = set(glob.glob(str(LOG_DIR / "medeia-oneshot-*")))
    yield
    for path in set(glob.glob(str(LOG_DIR / "medeia-oneshot-*"))) - before:
        try:
            os.unlink(path)
        except OSError:
            pass


def _run(pipeline: str, cwd: Path, env_extra=None):
    env = dict(os.environ)
    env.pop("MM_NO_RICH_LIVE", None)
    env.update(env_extra or {})
    before = set(glob.glob(str(LOG_DIR / "medeia-oneshot-*.log")))
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "cli_entry.py"), "pipeline", "--pipeline", pipeline, "--metadata-json", META],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
    )
    new = sorted(set(glob.glob(str(LOG_DIR / "medeia-oneshot-*.log"))) - before)
    assert len(new) == 1, (proc.stdout, proc.stderr, new)
    log = Path(new[0])
    status = json.loads(log.with_suffix(".status.json").read_text(encoding="utf-8"))
    return proc, log.read_text(encoding="utf-8"), status


def test_success_writes_log_and_status_from_any_cwd(tmp_path: Path) -> None:
    proc, text, status = _run(".help", tmp_path)
    assert proc.returncode == 0
    assert proc.stdout == "" and proc.stderr == ""  # everything goes to the log
    assert "command: .help" in text
    assert "python: " + sys.executable in text
    assert "exit code: 0" in text
    assert status["state"] == "completed" and status["exit_code"] == 0
    assert not (tmp_path / "medios.db").exists()  # db location does not follow cwd


def test_validation_error_is_logged_and_marked_failed(tmp_path: Path) -> None:
    proc, text, status = _run("definitely-not-a-command --x", tmp_path)
    assert proc.returncode != 0
    assert status["state"] == "failed" and status["exit_code"] == proc.returncode
    assert status["error"]
    assert "exit code: %d" % proc.returncode in text


def test_watchdog_aborts_hung_run(tmp_path: Path) -> None:
    code = (
        "import sys, time; sys.path.insert(0, %r)\n"
        "import scripts.cli_entry as e\n"
        "e._run_cli = lambda args: time.sleep(60)\n"
        "sys.exit(e.main(['pipeline','--pipeline','x','--metadata-json','{}']))\n"
    ) % str(ROOT)
    before = set(glob.glob(str(LOG_DIR / "medeia-oneshot-*.log")))
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "MM_ONESHOT_TIMEOUT": "1"},
    )
    assert proc.returncode == 124
    new = sorted(set(glob.glob(str(LOG_DIR / "medeia-oneshot-*.log"))) - before)
    assert new
    log = Path(new[0])
    assert "exceeded" in log.read_text(encoding="utf-8")
    status = json.loads(log.with_suffix(".status.json").read_text(encoding="utf-8"))
    assert status["state"] == "failed" and status["exit_code"] == 124
