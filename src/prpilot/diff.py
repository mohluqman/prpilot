"""Diff parsing utilities.

We deliberately keep this hand-rolled rather than pulling in `unidiff` — the
formats we care about (unified diff, with or without `diff --git` headers) are
small, and a single dependency-free parser is easier to audit.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FileDiff:
    path: str
    hunks: list[str] = field(default_factory=list)
    is_new: bool = False
    is_deleted: bool = False

    @property
    def patch(self) -> str:
        return "\n".join(self.hunks).strip("\n")


def parse_unified_diff(text: str) -> list[FileDiff]:
    """Split a unified diff into per-file FileDiff records.

    Handles `diff --git a/x b/x` style headers and falls back to `+++ b/path`
    when no git header is present.
    """
    files: list[FileDiff] = []
    current: FileDiff | None = None
    lines = text.splitlines()

    def _flush() -> None:
        nonlocal current
        if current is not None and current.hunks:
            files.append(current)
        current = None

    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("diff --git "):
            _flush()
            # diff --git a/<path> b/<path>
            parts = line.split(" ")
            path = parts[-1][2:] if parts[-1].startswith("b/") else parts[-1]
            current = FileDiff(path=path)
            current.hunks.append(line)
        elif line.startswith("--- ") and current is None:
            # plain unified diff with no git header
            _flush()
            current = FileDiff(path="(unknown)")
            current.hunks.append(line)
        elif line.startswith("+++ ") and current is not None:
            target = line[4:].strip()
            if target.startswith("b/"):
                target = target[2:]
            if current.path in ("(unknown)", "") or current.path.startswith("a/"):
                current.path = target
            current.hunks.append(line)
        elif line.startswith("new file mode") and current is not None:
            current.is_new = True
            current.hunks.append(line)
        elif line.startswith("deleted file mode") and current is not None:
            current.is_deleted = True
            current.hunks.append(line)
        else:
            if current is not None:
                current.hunks.append(line)
        i += 1

    _flush()
    return files
