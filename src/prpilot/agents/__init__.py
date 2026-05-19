"""Agent package: each module exposes a single `run(...)` callable."""

from . import diff_reader, security, style, synthesizer

__all__ = ["diff_reader", "security", "style", "synthesizer"]
