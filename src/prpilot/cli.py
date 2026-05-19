"""PRPilot CLI entrypoint."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from . import __version__
from .llm import MimoClient
from .pipeline import review_diff


console = Console()


def _read_diff(diff_file: str | None, from_git: str | None) -> str:
    if diff_file:
        return Path(diff_file).read_text(encoding="utf-8")
    if from_git:
        # Accept either a single ref ("main") or a range ("main..HEAD").
        rev = from_git if ".." in from_git else f"{from_git}...HEAD"
        result = subprocess.run(
            ["git", "diff", rev],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise click.UsageError(
        "No diff provided. Pass --file, --from-git <ref>, or pipe a diff on stdin."
    )


@click.command()
@click.option("--file", "diff_file", type=click.Path(exists=True, dir_okay=False), help="Path to a unified-diff file.")
@click.option("--from-git", "from_git", help="Git ref or range. Bare ref expands to '<ref>...HEAD'.")
@click.option("--raw/--rich", default=False, help="Print plain markdown instead of styled output.")
@click.version_option(__version__, prog_name="prpilot")
def main(diff_file: str | None, from_git: str | None, raw: bool) -> None:
    """Review a git diff using a multi-agent MiMo pipeline."""
    diff_text = _read_diff(diff_file, from_git)

    def progress(stage: str, detail: str) -> None:
        console.log(f"[dim]·[/dim] {stage}: {detail}")

    with MimoClient() as client:
        final, stats = review_diff(diff_text, client=client, progress=progress)

    footer = (
        f"calls={stats.mimo_calls} "
        f"prompt={stats.prompt_tokens} "
        f"completion={stats.completion_tokens} "
        f"reasoning={stats.reasoning_tokens}"
    )

    if raw:
        click.echo(final.markdown)
        click.echo()
        click.echo(f"--- {footer} ---")
        return

    console.print(Panel(Markdown(final.markdown), title="PRPilot review", border_style="cyan"))
    console.print(f"[dim]{footer}[/dim]")


if __name__ == "__main__":
    main()
