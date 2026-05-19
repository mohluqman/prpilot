"""Style agent — flags readability, naming, idiom, and structure issues."""

from __future__ import annotations

from dataclasses import dataclass

from ..diff import FileDiff
from ..llm import MimoClient
from .diff_reader import DiffSummary


SYSTEM = (
    "You are a style reviewer for Python and other common languages. "
    "Given a diff and a short structural summary, list concrete style "
    "issues introduced by the diff. Focus on: naming, dead code, "
    "redundant logic, unclear control flow, missing docstrings on public "
    "API, inconsistent return types. Be terse. Skip nitpicks that don't "
    "matter. If there are no issues, output exactly: NO_ISSUES.\n\n"
    "Output format (one issue per block, blank line between blocks):\n"
    "LINE: <line number or range from + side, or '?'>\n"
    "SEVERITY: nit|minor|major\n"
    "MESSAGE: <one sentence>\n"
)


@dataclass
class StyleFinding:
    line: str
    severity: str
    message: str


@dataclass
class StyleReport:
    path: str
    findings: list[StyleFinding]
    raw: str


def _parse(text: str) -> list[StyleFinding]:
    if text.strip().upper().startswith("NO_ISSUES"):
        return []
    findings: list[StyleFinding] = []
    block: dict[str, str] = {}
    for raw_line in text.splitlines() + [""]:
        line = raw_line.strip()
        if not line:
            if block:
                findings.append(
                    StyleFinding(
                        line=block.get("LINE", "?"),
                        severity=block.get("SEVERITY", "minor"),
                        message=block.get("MESSAGE", "").strip(),
                    )
                )
                block = {}
            continue
        for key in ("LINE", "SEVERITY", "MESSAGE"):
            if line.upper().startswith(f"{key}:"):
                block[key] = line.split(":", 1)[1].strip()
                break
    return [f for f in findings if f.message]


def run(client: MimoClient, file_diff: FileDiff, summary: DiffSummary) -> StyleReport:
    user = (
        f"File: {file_diff.path}\n"
        f"Summary: {summary.intent}\n"
        f"Entities: {summary.entities}\n\n"
        "DIFF:\n```\n"
        f"{file_diff.patch}\n"
        "```"
    )
    resp = client.chat(
        [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
        max_tokens=2500,
    )
    return StyleReport(path=file_diff.path, findings=_parse(resp.content), raw=resp.content)
