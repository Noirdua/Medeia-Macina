"""One-shot `pipeline` entry used by the mpv plugin when no REPL is running."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ROOT / "CLI.py"), *args],
        cwd=str(ROOT.parent),
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_cli_py_is_executable_entrypoint() -> None:
    result = _run("pipeline", "--pipeline", ".help")
    assert result.returncode == 0
    assert "Help" in (result.stdout + result.stderr)


def test_invalid_metadata_json_fails() -> None:
    result = _run("pipeline", "--pipeline", ".help", "--metadata-json", "{not json")
    assert result.returncode == 1
    # one-shot runs send all output to Log/medeia-oneshot-*.log
    logs = sorted((ROOT / "Log").glob("medeia-oneshot-*.log"), key=lambda p: p.stat().st_mtime)
    assert "metadata JSON" in logs[-1].read_text(encoding="utf-8")


def test_metadata_run_reports_failure_exit_code() -> None:
    metadata = json.dumps({"kind": "test", "mpv_notify": {"failure_text": "x", "ipc_path": "/nonexistent.sock"}})
    result = _run("pipeline", "--pipeline", "file -add -path /nonexistent/zzz", "--metadata-json", metadata)
    assert result.returncode == 1
