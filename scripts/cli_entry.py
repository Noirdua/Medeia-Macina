"""Packaged CLI entrypoint used by installers and console scripts.

This module provides the `main` entrypoint for `mm`/`medeia` and supports
running from a development checkout (by importing the top-level
`CLI.MedeiaCLI`) or when running tests that inject a legacy
`medeia_entry` shim into `sys.modules`.
"""

from __future__ import annotations

from typing import Optional, List
import importlib
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType


def _ensure_repo_root_on_sys_path(pkg_file: Optional[Path] = None) -> Optional[Path]:
    """Ensure the repository root (where top-level modules live) is importable.

    The project currently keeps key modules like `CLI.py` at the repo root.
    When `mm` is invoked from a different working directory, that repo root is
    not necessarily on `sys.path`, which breaks `import CLI`.

    We infer the repo root by walking up from this package location and looking
    for a sibling `CLI.py` or checking parent directories.

    `pkg_file` exists for unit tests; production uses this module's `__file__`.
    """
    try:
        pkg_dir = (pkg_file or Path(__file__)).resolve().parent
    except Exception:
        return

    # Strategy 1: Look for CLI.py in parent directories (starting from scripts parent)
    for parent in pkg_dir.parents:
        try:
            if (parent / "CLI.py").exists():
                parent_str = str(parent)
                if parent_str not in sys.path:
                    sys.path.insert(0, parent_str)
                return parent
        except Exception:
            continue
    
    # Strategy 2: If in a venv, check the .venv/.. path (project root)
    try:
        # If this file is in .../venv/lib/python3.x/site-packages/scripts/
        # then we want to go up to find the project root
        current = pkg_dir.resolve()
        for _ in range(20):  # Safety limit
            current = current.parent
            if (current / "CLI.py").exists():
                parent_str = str(current)
                if parent_str not in sys.path:
                    sys.path.insert(0, parent_str)
                return current
    except Exception:
        pass
    
    return None


def _strip_mode_args(args: List[str]) -> List[str]:
    """Strip --gui/--cli/--mode flags from argument list.

    The GUI/TUI mode has been discontinued. Any mode flags are silently
    consumed so they don't interfere with remaining argument parsing.
    """
    out: List[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        la = a.lower()
        if la in ("--gui", "-g", "--cli", "-c"):
            i += 1
            continue
        if la.startswith("--gui=") or la.startswith("--cli="):
            i += 1
            continue
        if la.startswith("--mode="):
            i += 1
            continue
        if la == "--mode":
            i += 2
            continue
        out.append(a)
        i += 1
    return out


def _run_api_frontend(clean_args: List[str]) -> Optional[int]:
    """Try to execute a one-shot command through the local API without importing CLI."""
    if "medeia_entry" in sys.modules or "pytest" in sys.modules:
        return None
    first = str(clean_args[0]) if clean_args else ""
    if first in {"api", "repl", "help"} or first.startswith("-"):
        return None
    if any(token in {"-h", "--help"} for token in clean_args):
        return None
    pipeline_text: Optional[str] = None
    if first == "pipeline":
        if any(
            token in {"--metadata-json", "-m", "--seeds-json", "-s"}
            or token.startswith("--metadata-json=")
            or token.startswith("--seeds-json=")
            for token in clean_args
        ):
            return None
        pipeline_text = ""
        for index, token in enumerate(clean_args):
            if token in {"--pipeline", "-p"} and index + 1 < len(clean_args):
                pipeline_text = str(clean_args[index + 1])
                break
            if token.startswith("--pipeline="):
                pipeline_text = token.split("=", 1)[1]
                break
        if not pipeline_text.strip():
            return None
    try:
        from medeia_api.client import run_command_via_api, run_tokens_via_api
    except Exception:
        return None
    try:
        if pipeline_text is not None:
            return run_command_via_api(pipeline_text)
        return run_tokens_via_api(list(clean_args))
    except Exception as exc:
        print(f"API frontend error: {exc}", file=sys.stderr)
        return 1


def _run_cli(clean_args: List[str]) -> int:
    """Run the CLI runner (MedeiaCLI) with cleaned argv list.

    The function supports three modes (in order):
      1) If a `medeia_entry` module is present in sys.modules (for tests/legacy
         scenarios), use it as the source of `MedeiaCLI`.
      2) If running from a development checkout, import the top-level `CLI` and
         use `MedeiaCLI` from there.
      3) Otherwise fail with a helpful message suggesting an editable install.
    """
    routed = _run_api_frontend(clean_args)
    if routed is not None:
        return int(routed)

    try:
        sys.argv[1:] = list(clean_args)
    except Exception:
        pass

    # 1) Check for an in-memory 'medeia_entry' module (tests/legacy installs)
    MedeiaCLI = None
    if "medeia_entry" in sys.modules:
        mod = sys.modules.get("medeia_entry")
        if hasattr(mod, "MedeiaCLI"):
            MedeiaCLI = getattr(mod, "MedeiaCLI")
        else:
            # Preserve the existing error message used by tests that inject a
            # dummy 'medeia_entry' without a `MedeiaCLI` attribute.
            raise ImportError(
                "Imported module 'medeia_entry' does not define 'MedeiaCLI' and direct import of top-level 'CLI' failed.\n"
                "Remedy: ensure the top-level 'medeia_entry' module exports 'MedeiaCLI' or run from the project root/debug the checkout."
            )

    # 2) If no in-memory module provided the class, try importing the repo-root CLI
    if MedeiaCLI is None:
        try:
            repo_root = _ensure_repo_root_on_sys_path()
            try:
                from SYS.database import DB_PATH
                from SYS.env_check import apply_debug_from_config

                apply_debug_from_config(DB_PATH)
            except Exception:
                pass
            from CLI import CLI as _M  # type: ignore
            MedeiaCLI = _M
        except Exception as exc:
            import traceback
            error_msg = (
                "Could not import CLI. This often means the project is not available on sys.path.\n"
                "Diagnostic info:\n"
                f"  - sys.executable: {sys.executable}\n"
                f"  - sys.path (first 5): {sys.path[:5]}\n"
                f"  - current working directory: {Path.cwd()}\n"
                f"  - this file: {Path(__file__).resolve()}\n"
            )
            try:
                repo = _ensure_repo_root_on_sys_path()
                if repo:
                    error_msg += f"  - detected repo root: {repo}\n"
                    cli_path = repo / "CLI.py"
                    error_msg += f"  - CLI.py exists at {cli_path}: {cli_path.exists()}\n"
            except Exception:
                pass
            error_msg += (
                "\nRemedy: Run 'pip install -e .' from the project root or re-run the bootstrap script.\n"
                "Set MM_DEBUG=1 to enable detailed diagnostics."
            )
            if os.environ.get("MM_DEBUG"):
                error_msg += f"\n\nTraceback:\n{traceback.format_exc()}"
            raise ImportError(error_msg) from exc

    try:
        app = MedeiaCLI()
        app.run()
        return 0
    except SystemExit as exc:
        return int(getattr(exc, "code", 0) or 0)



# ---------------------------------------------------------------------------
# One-shot mode (`pipeline --metadata-json ...`, launched by the mpv plugin
# when no REPL is running). Every run writes Log/medeia-oneshot-<ts>.log plus a
# matching .status.json, never touches a terminal, has a watchdog, and always
# reports a `completed` event back to mpv so its overlay cannot get stuck.
# ---------------------------------------------------------------------------

_ONESHOT_DEFAULT_TIMEOUT = 600.0
_ONESHOT_KEEP_LOGS = 25


def _is_oneshot(args: List[str]) -> bool:
    if "pipeline" not in args:
        return False
    return any(a in ("--metadata-json", "-m") or a.startswith("--metadata-json=") for a in args)


def _oneshot_metadata(args: List[str]) -> dict:
    import json

    raw = None
    for i, a in enumerate(args):
        if a in ("--metadata-json", "-m") and i + 1 < len(args):
            raw = args[i + 1]
        elif a.startswith("--metadata-json="):
            raw = a.split("=", 1)[1]
    try:
        data = json.loads(raw) if raw else {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _oneshot_pipeline_text(args: List[str]) -> str:
    for i, a in enumerate(args):
        if a in ("--pipeline", "-p") and i + 1 < len(args):
            return args[i + 1]
    return ""


def _oneshot_write_status(path: Path, payload: dict) -> None:
    import json

    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(str(tmp), str(path))
    except Exception:
        pass


def _oneshot_prune(log_dir: Path) -> None:
    try:
        logs = sorted(log_dir.glob("medeia-oneshot-*.log"))
        for old in logs[:-_ONESHOT_KEEP_LOGS]:
            for victim in (old, old.with_suffix(".status.json")):
                try:
                    victim.unlink()
                except Exception:
                    pass
    except Exception:
        pass


def _oneshot_tail_error(log_path: Path) -> str:
    try:
        lines = [ln.strip() for ln in log_path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    except Exception:
        return ""
    skip = ("====", "command:", "python:", "cwd:", "root:", "started:", "argv:", "exit code:")
    for ln in reversed(lines):
        ln = ln.strip("│ ")
        if ln and not ln.lower().startswith(skip) and not set(ln) <= set("-=+|─╭╮╰╯ "):
            return ln[:200]
    return ""


def _run_oneshot(clean_args: List[str], root: Path) -> int:
    import io
    import threading
    import time
    import traceback

    os.environ.setdefault("MM_ROOT", str(root))  # medios.db must not depend on cwd
    os.environ["MM_NO_RICH_LIVE"] = "1"  # no Live/cursor control; output goes to a file

    log_dir = root / "Log"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    stamp = time.strftime("%Y%m%d-%H%M%S") + "-%d" % os.getpid()
    log_path = log_dir / ("medeia-oneshot-%s.log" % stamp)
    status_path = log_path.with_suffix(".status.json")
    metadata = _oneshot_metadata(clean_args)
    command_text = _oneshot_pipeline_text(clean_args)

    log_fh = None
    try:
        log_fh = open(log_path, "w", encoding="utf-8", errors="replace", buffering=1)
    except Exception:
        log_fh = None
    if log_fh is not None:
        try:  # route C-level/child output too
            os.dup2(log_fh.fileno(), 1)
            os.dup2(log_fh.fileno(), 2)
        except Exception:
            pass
        sys.stdout = log_fh
        sys.stderr = log_fh
    # Never report a terminal (Windows reports NUL as one) and never block on stdin.
    sys.stdin = io.StringIO("")

    log_ref = "Log/" + log_path.name
    print("==== medeia one-shot ====")
    print("started: " + time.strftime("%Y-%m-%d %H:%M:%S"))
    print("command: " + command_text)
    print("python: " + str(sys.executable))
    print("cwd: " + str(Path.cwd()))
    print("root: " + str(root))
    print("argv: " + repr([a for a in clean_args if not a.startswith("{")]))
    print("========================", flush=True)

    state = {"done": False}
    _oneshot_write_status(status_path, {"state": "running", "pid": os.getpid(), "log": str(log_path)})

    def _report(code: int, error: str) -> None:
        """Send the completed event (once) and write the final status file."""
        if state["done"]:
            return
        state["done"] = True
        try:
            import CLI as _cli  # type: ignore

            if not getattr(_cli, "MPV_COMPLETION_SENT", False):
                err = "" if code == 0 else ((error or "failed") + " (see " + log_ref + ")")
                _cli._notify_mpv_completion(
                    metadata,
                    {
                        "status": "completed" if code == 0 else "failed",
                        "success": code == 0,
                        "error": err,
                        "command_text": command_text,
                    },
                )
        except Exception:
            traceback.print_exc()
        _oneshot_write_status(
            status_path,
            {"state": "completed" if code == 0 else "failed", "exit_code": code, "error": error, "log": str(log_path)},
        )

    try:
        timeout = float(os.environ.get("MM_ONESHOT_TIMEOUT") or _ONESHOT_DEFAULT_TIMEOUT)
    except Exception:
        timeout = _ONESHOT_DEFAULT_TIMEOUT

    def _watchdog() -> None:
        print("\nERROR: one-shot run exceeded %.0fs; aborting" % timeout, flush=True)
        try:
            for tid, frame in sys._current_frames().items():
                print("--- thread %s ---" % tid)
                traceback.print_stack(frame, file=sys.stdout)
        except Exception:
            pass
        _report(124, "timed out after %.0fs" % timeout)
        try:
            sys.stdout.flush()
        finally:
            os._exit(124)

    timer = threading.Timer(timeout, _watchdog)
    timer.daemon = True
    timer.start()

    code = 1
    error = ""
    try:
        code = _run_cli(clean_args)
    except BaseException as exc:  # noqa: BLE001 - last line of defence
        code = 1
        error = "%s: %s" % (type(exc).__name__, exc)
        traceback.print_exc()
    finally:
        timer.cancel()
        if code and not error:
            error = _oneshot_tail_error(log_path)
        print("exit code: %s" % code, flush=True)
        _report(code, error)
        _oneshot_prune(log_dir)
        try:
            sys.stdout.flush()
        except Exception:
            pass
    return code


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point for console_scripts.

    Accepts an optional argv list (useful for testing). Mode flags are parsed
    and removed before dispatching to the selected runner.
    """
    args = list(argv) if argv is not None else list(sys.argv[1:])

    clean_args = _strip_mode_args(args)

    # The repo root must win on sys.path before anything from SYS/CLI is
    # imported, otherwise a `pip install -e` of another checkout is used.
    repo_root = _ensure_repo_root_on_sys_path()

    if _is_oneshot(clean_args):
        return _run_oneshot(clean_args, repo_root or Path(__file__).resolve().parents[1])

    # Early environment sanity check to detect urllib3/urllib3-future conflicts.
    # When a broken urllib3 is detected we print an actionable message and
    # exit early to avoid confusing import-time errors later during startup.
    try:
        from SYS.env_check import ensure_urllib3_ok

        try:
            ensure_urllib3_ok(exit_on_error=True)
        except SystemExit as exc:
            # Bubble out the exit code as the CLI return value for clearer
            # behavior in shell sessions and scripts.
            return int(getattr(exc, "code", 2) or 2)
    except Exception:
        # If the sanity check itself cannot be imported or run, don't block
        # startup; we'll continue and let normal import errors surface.
        pass

    # Support quoting a pipeline (or even a single full command) on the command line.
    #
    # - If the user provides a single argument that contains a pipe character,
    #   treat it as a pipeline and rewrite the args to call the internal `pipeline`
    #   subcommand so existing CLI pipeline handling is used.
    #
    # - If the user provides a single argument that contains whitespace but no pipe,
    #   expand it into argv tokens (PowerShell commonly encourages quoting strings).
    #
    # Examples:
        #    mm "download-file <url> | add-tag 'x' | add-file -instance local"
        #    mm "download-file '<url>' -query 'format:720' -path 'C:\\out'"
    if len(clean_args) == 1:
        single = clean_args[0]
        if "|" in single and not single.startswith("-"):
            clean_args = ["pipeline", "--pipeline", single]
        elif (not single.startswith("-")) and any(ch.isspace() for ch in single):
            try:
                from SYS.cli_syntax import split_shell_tokens

                expanded = split_shell_tokens(single)
                if expanded:
                    clean_args = list(expanded)
            except Exception:
                pass

    # Default to CLI if --cli is requested or no explicit mode provided.
    return _run_cli(clean_args)


if __name__ == "__main__":
    raise SystemExit(main())
