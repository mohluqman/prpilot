"""Run the full PRPilot pipeline on examples/sample_diff.patch.

This is the baseline harness: it actually calls MiMo, prints the structured
output, and exits with a non-zero code if the LLM produced nothing usable.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from prpilot.llm import MimoClient  # noqa: E402
from prpilot.pipeline import review_diff  # noqa: E402


def main() -> int:
    diff_path = ROOT / "examples" / "sample_diff.patch"
    diff_text = diff_path.read_text(encoding="utf-8")

    print("== PRPilot baseline run ==")
    print(f"diff: {diff_path}")
    print(f"bytes: {len(diff_text)}")
    print()

    started = time.time()

    def progress(stage: str, detail: str) -> None:
        elapsed = time.time() - started
        print(f"[{elapsed:6.2f}s] {stage:<12} {detail}")

    with MimoClient() as client:
        final, stats = review_diff(diff_text, client=client, progress=progress)

    elapsed = time.time() - started
    print()
    print("== per-file findings ==")
    for fr in final.per_file:
        print()
        print(f"-- {fr.path} --")
        print(f"intent  : {fr.summary.intent}")
        print(f"entities: {fr.summary.entities}")
        print(f"risks   : {fr.summary.risk_areas}")
        print("style:")
        if not fr.style.findings:
            print("  (none)")
        for f in fr.style.findings:
            print(f"  [{f.severity}] line {f.line}: {f.message}")
        print("security:")
        if not fr.security.findings:
            print("  (none)")
        for f in fr.security.findings:
            print(f"  [{f.severity}/{f.category}] line {f.line}: {f.message}")

    print()
    print("== final review (markdown) ==")
    print(final.markdown)
    print()
    print("== stats ==")
    print(
        json.dumps(
            {
                "mimo_calls": stats.mimo_calls,
                "prompt_tokens": stats.prompt_tokens,
                "completion_tokens": stats.completion_tokens,
                "reasoning_tokens": stats.reasoning_tokens,
                "elapsed_seconds": round(elapsed, 2),
            },
            indent=2,
        )
    )

    if not final.markdown.strip():
        print("ERROR: final review markdown is empty.", file=sys.stderr)
        return 2
    if stats.mimo_calls < 4:
        print(f"ERROR: expected >=4 MiMo calls, got {stats.mimo_calls}.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
