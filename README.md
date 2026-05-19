# PRPilot

Local-first multi-agent code review for git diffs. PRPilot reads a unified diff,
runs it through a small pipeline of specialised reviewers (context, style,
security), and produces a per-file review you can paste into a PR comment.

Powered by Xiaomi MiMo as the reasoning backbone.

## Why

Most "AI code review" tooling is a hosted service that ships your diffs to
someone else's cluster. PRPilot does the opposite: it talks to a MiMo endpoint
you run yourself, on a port you control, and exits when it's done. No daemon,
no webhook, no telemetry.

The pipeline is multi-agent on purpose. A single prompt that tries to do
"summarise + style + security + format" tends to hedge — it produces opinions
on everything and convictions about nothing. Splitting the work into a context
agent, a style agent, and a security agent, then letting a synthesizer
deduplicate, gives noticeably tighter comments at the cost of ~4 LLM calls per
file.

## Pipeline

```
unified diff
   │
   ▼
parse_unified_diff  ──► [FileDiff, FileDiff, ...]
   │
   ├──► diff_reader   (intent, entities, risk areas)
   ├──► style         (naming, dead code, idioms)
   └──► security      (injection, secrets, authz, ...)
            │
            ▼
       synthesizer   ──► final markdown review
```

Each agent is one prompt and one parser, in `src/prpilot/agents/`. Swap, fork,
or add agents without touching the rest.

## Install

Requires Python 3.9+ and a reachable MiMo endpoint.

```sh
git clone <this repo> prpilot
cd prpilot
python -m venv .venv && . .venv/bin/activate
pip install -e .
```

Configure the endpoint via environment variables. Defaults shown:

```sh
export PRPILOT_MIMO_URL=http://localhost:20128/v1
export PRPILOT_MIMO_KEY=bagol
export PRPILOT_MIMO_MODEL=xmtp/mimo-v2.5-pro
```

## Usage

Three ways to feed PRPilot a diff:

```sh
# from a file
prpilot --file examples/sample_diff.patch

# from a git ref (expands to '<ref>...HEAD')
prpilot --from-git main

# from stdin
git diff main...HEAD | prpilot
```

Add `--raw` for plain markdown output suitable for piping into `gh pr comment`.

## Example output

Run against `examples/sample_diff.patch` (a buggy `billing/discount.py`):

```
## billing/discount.py
Summary: Adds customer discount lookup and invoice export features while
introducing hardcoded secrets, SQL injection, and command injection
vulnerabilities.
Comments:
- [critical] line 6: ADMIN_TOKEN is a hardcoded production key (PLACEHOLDER_SECRET_KEY).
  Rotate immediately and move to a secrets manager.
- [high] lines 18-19: lookup_customer_discount builds its SQL query via
  string concatenation of customer_id. Parameterize with the driver's
  placeholder syntax to prevent SQL injection.
- [high] lines 23-27: export_invoice passes user-controlled invoice_id and
  out_dir directly into os.system. Replace with subprocess.run using a
  fixed command template and validated arguments.
- [minor] line 2: import subprocess is unused.
```

A full captured run lives in `baseline.log`.

## Reproducing the baseline

```sh
python scripts/run_baseline.py > baseline.log
```

The script runs the pipeline end-to-end against `examples/sample_diff.patch`
and prints stats: MiMo calls, prompt/completion/reasoning tokens, wall time.
Useful as a smoke test after changing prompts.

## Tests

```sh
python -m unittest discover tests
```

`tests/test_llm.py` is a live smoke test against the MiMo endpoint. It
auto-skips when the endpoint is unreachable, or when `PRPILOT_SKIP_LIVE=1`.

## Notes on MiMo

MiMo is a reasoning model — it spends tokens on hidden chain-of-thought before
emitting visible content. The client wrapper sets `max_tokens` to 3000 by
default and transparently retries with a higher cap when `finish_reason` is
`length` and content is empty. If you tighten `max_tokens`, expect occasional
empty replies on longer diffs.

## License

MIT. See `LICENSE`.
