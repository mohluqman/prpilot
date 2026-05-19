"""Synthesizer — merges per-file findings into a final review."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..llm import MimoClient
from .diff_reader import DiffSummary
from .security import SecurityReport
from .style import StyleReport


SYSTEM = (
    "You are the lead reviewer assembling a final pull-request review from "
    "structured findings produced by upstream agents. Deduplicate, drop "
    "obvious nits if a higher-severity issue covers the same line, and "
    "rewrite each comment in the voice of a senior engineer: terse, "
    "specific, no fluff. Group output by file. Use this exact format:\n\n"
    "## <path>\n"
    "Summary: <one sentence on the change>\n"
    "Comments:\n"
    "- [severity] line <n>: <message>\n"
    "- ...\n"
    "(or 'No blocking issues.' if there are none)\n"
)


@dataclass
class FileReview:
    path: str
    summary: DiffSummary
    style: StyleReport
    security: SecurityReport


@dataclass
class FinalReview:
    markdown: str
    per_file: list[FileReview] = field(default_factory=list)


def _render_findings(reviews: list[FileReview]) -> str:
    chunks: list[str] = []
    for r in reviews:
        chunks.append(f"FILE: {r.path}")
        chunks.append(f"INTENT: {r.summary.intent}")
        chunks.append(f"ENTITIES: {r.summary.entities}")
        chunks.append("STYLE_FINDINGS:")
        if not r.style.findings:
            chunks.append("  (none)")
        for f in r.style.findings:
            chunks.append(f"  - line={f.line} severity={f.severity} :: {f.message}")
        chunks.append("SECURITY_FINDINGS:")
        if not r.security.findings:
            chunks.append("  (none)")
        for f in r.security.findings:
            chunks.append(
                f"  - line={f.line} severity={f.severity} category={f.category} :: {f.message}"
            )
        chunks.append("")
    return "\n".join(chunks).strip()


def run(client: MimoClient, reviews: list[FileReview]) -> FinalReview:
    payload = _render_findings(reviews)
    resp = client.chat(
        [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": payload},
        ],
        max_tokens=3500,
    )
    return FinalReview(markdown=resp.content.strip(), per_file=reviews)
