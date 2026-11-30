from __future__ import annotations

import json
import subprocess
from typing import List, Optional

_PATH_FLAGS = {"-path", "--path"}
_ELLIPSIS = {"...", "…"}


def pick_path(title: str = "Select a file or folder") -> str:
    picked = _pick_path_tk(title)
    if picked is not None:
        return picked
    return _pick_path_powershell(title)


def line_has_path_ellipsis(command: str) -> bool:
    from SYS.cli_syntax import tokenize_command

    try:
        tokens = tokenize_command(command)
    except Exception:
        return False
    return _needs_picker(tokens)


def replace_path_ellipsis(command: str) -> Optional[str]:
    return expand_path_ellipsis(command)


def expand_path_ellipsis(command: str) -> Optional[str]:
    from SYS.cli_syntax import tokenize_command

    try:
        tokens = tokenize_command(command)
    except Exception:
        return command
    if not _needs_picker(tokens):
        return command
    out: List[str] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        nxt = tokens[index + 1] if index + 1 < len(tokens) else ""
        if str(token).lower() in _PATH_FLAGS and nxt in _ELLIPSIS:
            picked = pick_path()
            if not picked:
                return None
            out.append(token)
            out.append(picked)
            index += 2
            continue
        out.append(token)
        index += 1
    return " ".join(_quote_token(token) for token in out)


def _needs_picker(tokens: List[str]) -> bool:
    for index, token in enumerate(tokens):
        if str(token).lower() not in _PATH_FLAGS:
            continue
        nxt = tokens[index + 1] if index + 1 < len(tokens) else ""
        if nxt in _ELLIPSIS:
            return True
    return False


def _quote_token(token: str) -> str:
    text = str(token)
    if text == "|":
        return text
    if text and not any(ch.isspace() for ch in text) and '"' not in text:
        return text
    return '"' + text.replace('"', "") + '"'


def _pick_path_tk(title: str) -> Optional[str]:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception:
        return None
    try:
        root = tk.Tk()
        root.withdraw()
        try:
            root.wm_attributes("-topmost", True)
        except Exception:
            pass
        choice = {"value": "", "kind": ""}
        win = tk.Toplevel(root)
        win.title(title)
        try:
            win.wm_attributes("-topmost", True)
        except Exception:
            pass
        tk.Label(win, text="Pick a file or a folder for -path").pack(padx=16, pady=(12, 8))
        row = tk.Frame(win)
        row.pack(padx=16, pady=(0, 12))

        def _finish(kind: str) -> None:
            choice["kind"] = kind
            win.destroy()

        tk.Button(row, text="File", width=12, command=lambda: _finish("file")).pack(side="left", padx=4)
        tk.Button(row, text="Folder", width=12, command=lambda: _finish("folder")).pack(side="left", padx=4)
        tk.Button(row, text="Cancel", width=12, command=lambda: _finish("")).pack(side="left", padx=4)
        win.grab_set()
        root.wait_window(win)
        kind = choice["kind"]
        if kind == "file":
            choice["value"] = filedialog.askopenfilename(title="Select file")
        elif kind == "folder":
            choice["value"] = filedialog.askdirectory(title="Select folder")
        try:
            root.destroy()
        except Exception:
            pass
        return str(choice["value"] or "").strip()
    except Exception:
        return None


def _pick_path_powershell(title: str) -> str:
    script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        f"$title = {json.dumps(title)}; "
        "$ask = New-Object System.Windows.Forms.Form; "
        "$ask.Text = $title; $ask.Width = 360; $ask.Height = 140; $ask.StartPosition = 'CenterScreen'; $ask.TopMost = $true; "
        "$file = New-Object System.Windows.Forms.Button; $file.Text = 'File'; $file.Left = 20; $file.Top = 30; $file.Width = 90; "
        "$folder = New-Object System.Windows.Forms.Button; $folder.Text = 'Folder'; $folder.Left = 125; $folder.Top = 30; $folder.Width = 90; "
        "$cancel = New-Object System.Windows.Forms.Button; $cancel.Text = 'Cancel'; $cancel.Left = 230; $cancel.Top = 30; $cancel.Width = 90; "
        "$script:kind = ''; "
        "$file.Add_Click({ $script:kind = 'file'; $ask.Close() }); "
        "$folder.Add_Click({ $script:kind = 'folder'; $ask.Close() }); "
        "$cancel.Add_Click({ $script:kind = ''; $ask.Close() }); "
        "$ask.Controls.AddRange(@($file, $folder, $cancel)); "
        "[void]$ask.ShowDialog(); "
        "if ($script:kind -eq 'file') { $d = New-Object System.Windows.Forms.OpenFileDialog; $d.Title = 'Select file'; if ($d.ShowDialog() -eq 'OK') { $d.FileName } } "
        "elseif ($script:kind -eq 'folder') { $d = New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description = 'Select folder'; if ($d.ShowDialog() -eq 'OK') { $d.SelectedPath } }"
    )
    try:
        completed = subprocess.run(
            ["powershell", "-STA", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            check=False,
        )
    except Exception:
        return ""
    return str(completed.stdout or "").strip()
