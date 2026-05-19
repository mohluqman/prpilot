"""Pipeline orchestration — wires the agents together."""

from __future__ import annotations

from dataclasses import dataclass

from .agents import diff_reader, security, style, synthesizer
from .agents.synthesizer import FileReview, FinalReview
from .diff import FileDiff, parse_unified_diff
from .llm import MimoClient


@dataclass
class PipelineStats:
    mimo_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0


class CountingClient:
    """Wraps MimoClient and tracks call/token totals."""

    def __init__(self, inner: MimoClient) -> None:
        self._inner = inner
        self.stats = PipelineStats()

    def chat(self, messages, **kwargs):
        resp = self._inner.chat(messages, **kwargs)
        self.stats.mimo_calls += 1
        self.stats.prompt_tokens += resp.prompt_tokens
        self.stats.completion_tokens += resp.completion_tokens
        self.stats.reasoning_tokens += resp.reasoning_tokens
        return resp

    def close(self) -> None:
        self._inner.close()


def review_diff(
    diff_text: str,
    *,
    client: MimoClient | None = None,
    progress=None,
) -> tuple[FinalReview, PipelineStats]:
    """Run the full pipeline on a unified-diff string.

    `progress` is an optional callable(stage: str, detail: str) -> None used by
    the CLI to render live status without coupling the core to rich.
    """
    files: list[FileDiff] = parse_unified_diff(diff_text)
    if not files:
        raise ValueError("No file diffs detected in input.")

    own_client = client is None
    base = client or MimoClient()
    counter = CountingClient(base)

    def _emit(stage: str, detail: str = "") -> None:
        if progress:
            progress(stage, detail)

    file_reviews: list[FileReview] = []
    try:
        for fd in files:
            _emit("diff_reader", fd.path)
            summary = diff_reader.run(counter, fd)

            _emit("style", fd.path)
            style_rep = style.run(counter, fd, summary)

            _emit("security", fd.path)
            sec_rep = security.run(counter, fd, summary)

            file_reviews.append(
                FileReview(path=fd.path, summary=summary, style=style_rep, security=sec_rep)
            )

        _emit("synthesizer", f"{len(file_reviews)} file(s)")
        final = synthesizer.run(counter, file_reviews)
    finally:
        if own_client:
            counter.close()

    return final, counter.stats
