"""Recursive directory walk. Package core, file scanner.py.

The walk is iterative through os.scandir, so nesting depth is not
limited by the recursion stack. A parent entry always precedes its
children, and the UI builds the tree on this property without a second
pass.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".idea", ".vscode", "node_modules"}


@dataclass
class ScanEntry:
    path: Path
    is_dir: bool
    size: int = 0


def scan_directory(root, cancel_event=None, progress_cb=None) -> list[ScanEntry]:
    root = Path(root)
    entries: list[ScanEntry] = []
    stack = [root]
    while stack:
        if cancel_event is not None and cancel_event.is_set():
            break
        current = stack.pop()
        try:
            with os.scandir(current) as iterator:
                children = sorted(
                    iterator,
                    key=lambda e: (not e.is_dir(follow_symlinks=False), e.name.lower()),
                )
        except OSError:
            continue
        for entry in children:
            if entry.name.startswith("."):
                continue
            if entry.is_dir(follow_symlinks=False):
                if entry.name in SKIP_DIRS:
                    continue
                path = Path(entry.path)
                entries.append(ScanEntry(path, True))
                stack.append(path)
            elif entry.is_file(follow_symlinks=False):
                try:
                    size = entry.stat().st_size
                except OSError:
                    size = 0
                entries.append(ScanEntry(Path(entry.path), False, size))
        if progress_cb is not None and len(entries) % 500 < len(children) + 1:
            progress_cb(len(entries))
    return entries
