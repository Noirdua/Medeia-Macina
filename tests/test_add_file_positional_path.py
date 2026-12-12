"""`file -add` with a bare positional source path (mpv screenshot save)."""

from __future__ import annotations

import os

from SYS.cli_syntax import split_pipeline_stages, split_shell_tokens
from SYS.cmdlet_spec import parse_cmdlet_args
from cmdlet.file.add_core import Add_File, CMDLET

# Exact command queued by the mpv screenshot action (line break in the pasted
# report was terminal wrapping).
SCREENSHOT_CMD = (
    'file -add -plugin hydrusnetwork -instance "rpi" '
    '"C:\\\\Users\\\\Admin\\\\AppData\\\\Local\\\\Temp/REALITY is SHIFTING! IS THIS REAL_ 2026-12-11 19_48_6s.png" '
    '-url "https://www.youtube.com/watch?v=8YtSy-Bnhbw"'
)


def _stage_args(command: str) -> list[str]:
    stage = split_pipeline_stages(command)[0]
    return split_shell_tokens(stage)[2:]


def test_screenshot_positional_path_is_path_not_plugin() -> None:
    parsed = parse_cmdlet_args(_stage_args(SCREENSHOT_CMD), CMDLET)
    assert parsed.get("plugin") == "hydrusnetwork"
    assert parsed.get("instance") == "rpi"
    assert parsed.get("path", "").endswith("19_48_6s.png")
    assert "Temp" in parsed["path"]
    assert parsed.get("url") == "https://www.youtube.com/watch?v=8YtSy-Bnhbw"


def test_screenshot_command_passes_preflight() -> None:
    err = Add_File.validate_preflight_args(_stage_args(SCREENSHOT_CMD), {})
    # hydrusnetwork may be unconfigured here; the path must not be reported as the plugin.
    assert err is None or ".png" not in err


def test_positional_path_before_flags() -> None:
    parsed = parse_cmdlet_args(
        _stage_args('file -add "C:/x/y.png" -plugin hydrusnetwork -instance rpi'), CMDLET
    )
    assert parsed.get("path") == "C:/x/y.png"
    assert parsed.get("plugin") == "hydrusnetwork"


def test_explicit_path_flag_unchanged() -> None:
    parsed = parse_cmdlet_args(
        _stage_args('file -add -plugin hydrusnetwork -instance "rpi" -path "C:/x/y.png"'), CMDLET
    )
    assert parsed.get("path") == "C:/x/y.png"
    assert parsed.get("plugin") == "hydrusnetwork"


def test_windows_doubled_backslashes_collapse(monkeypatch) -> None:
    import cmdlet.file.add_core as mod

    monkeypatch.setattr(mod.os, "name", "nt")
    doubled = "C:" + "\\" * 2 + "Users" + "\\" * 2 + "Admin" + "\\" * 2 + "Temp/x y.png"
    assert mod.Add_File._normalize_windows_source_path(doubled) == "C:\\Users\\Admin\\Temp/x y.png"
    unc = "\\" * 2 + "srv" + "\\" * 2 + "share" + "\\" * 2 + "a.png"
    assert mod.Add_File._normalize_windows_source_path(unc) == unc
    monkeypatch.setattr(mod.os, "name", "posix")
    assert mod.Add_File._normalize_windows_source_path(doubled) == doubled


def test_windows_tokenization_of_screenshot_command(monkeypatch) -> None:
    # On Windows the tokenizer treats backslash as literal, so the doubled
    # backslashes written by Lua survive into the path token.
    import SYS.cli_syntax as syntax

    monkeypatch.setattr(syntax.os, "name", "nt")
    tokens = split_shell_tokens(split_pipeline_stages(SCREENSHOT_CMD)[0])
    path_token = tokens[6]
    assert path_token.startswith("C:\\\\Users")
    parsed = parse_cmdlet_args(tokens[2:], CMDLET)
    assert parsed.get("plugin") == "hydrusnetwork"
    assert parsed.get("path") == path_token
