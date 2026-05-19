"""Security agent — flags injection, auth, secrets, unsafe deserialization, etc."""

from __future__ import annotations

from dataclasses import dataclass

from ..diff import FileDiff
from ..llm import MimoClient
from .diff_reader import DiffSummary


SYSTEM = (
    "You are a security reviewer. Given a diff and structural summary, "
    "flag concrete security issues introduced or worsened by the diff. "
    "Categories to consider: injection (SQL, shell, template), unsafe "
    "deserialization, hardcoded secrets, weak crypto, missing authz checks, "
    "TOCTOU, path traversal, unvalidated input, SSRF, unsafe defaults. "
    "Do not invent issues. If none apply, output exactly: NO_ISSUES.\n\n"
    "Output format (one finding per block, blank line between blocks):\n"
    "LINE: <line number or range, or '?'>\n"
    "SEVERITY: low|medium|high|critical\n"
    "CATEGORY: <short tag, e.g. injection, secrets, authz>\n"
    "MESSAGE: <one or two sentences with the concrete risk>\n"
)


@dataclass
class SecurityFinding:
    line: str
    severity: str
    category: str
    message: str


@dataclass
class SecurityReport:
    path: str
    findings: list[SecurityFinding]
    raw: str


def _parse(text: str) -> list[SecurityFinding]:
    if text.strip().upper().startswith("NO_ISSUES"):
        return []
    findings: list[SecurityFinding] = []
    block: dict[str, str] = {}
    for raw_line in text.splitlines() + [""]:
        line = raw_line.strip()
        if not line:
            if block:
                findings.append(
                    SecurityFinding(
                        line=block.get("LINE", "?"),
                        severity=block.get("SEVERITY", "medium"),
                        category=block.get("CATEGORY", "general"),
                        message=block.get("MESSAGE", "").strip(),
                    )
                )
                block = {}
            continue
        for key in ("LINE", "SEVERITY", "CATEGORY", "MESSAGE"):
            if line.upper().startswith(f"{key}:"):
                block[key] = line.split(":", 1)[1].strip()
                break
    return [f for f in findings if f.message]


def run(client: MimoClient, file_diff: FileDiff, summary: DiffSummary) -> SecurityReport:
    user = (
        f"File: {file_diff.path}\n"
        f"Summary: {summary.intent}\n"
        f"Risk areas (from upstream): {summary.risk_areas}\n\n"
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
    return SecurityReport(
        path=file_diff.path,
        findings=_parse(resp.content),
        raw=resp.content,
    )
