"""Diff-reader agent.

Produces a short structural summary of each file change: what the change is
*about*, what entities are touched, what the apparent intent is. Downstream
agents condition on this so they don't each re-derive context from raw diff.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..diff import FileDiff
from ..llm import MimoClient


SYSTEM = (
    "You are a senior code reviewer. Given a unified diff for a single file, "
    "produce a terse structural summary so other reviewers can do their job "
    "without re-parsing the diff. Output format, no preamble:\n\n"
    "INTENT: <one sentence on what this change is doing>\n"
    "ENTITIES: <comma-separated list of functions/classes/symbols touched>\n"
    "RISK_AREAS: <comma-separated short tags, e.g. error-handling, io, auth, perf>\n"
)


@dataclass
class DiffSummary:
    path: str
    intent: str
    entities: str
    risk_areas: str
    raw: str


def _parse(text: str) -> tuple[str, str, str]:
    intent = entities = risks = ""
    for line in text.splitlines():
        s = line.strip()
        if s.upper().startswith("INTENT:"):
            intent = s.split(":", 1)[1].strip()
        elif s.upper().startswith("ENTITIES:"):
            entities = s.split(":", 1)[1].strip()
        elif s.upper().startswith("RISK_AREAS:") or s.upper().startswith("RISK AREAS:"):
            risks = s.split(":", 1)[1].strip()
    return intent, entities, risks


def run(client: MimoClient, file_diff: FileDiff) -> DiffSummary:
    user = (
        f"File: {file_diff.path}\n"
        f"New file: {file_diff.is_new}\n"
        f"Deleted: {file_diff.is_deleted}\n\n"
        "DIFF:\n```\n"
        f"{file_diff.patch}\n"
        "```"
    )
    resp = client.chat(
        [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
        max_tokens=2000,
    )
    intent, entities, risks = _parse(resp.content)
    return DiffSummary(
        path=file_diff.path,
        intent=intent,
        entities=entities,
        risk_areas=risks,
        raw=resp.content,
    )
