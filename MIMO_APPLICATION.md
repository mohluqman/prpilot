# PRPilot — MiMo 100T Grant Application

**Project:** PRPilot — Automated Multi-Agent Code Review Pipeline
**Applicant Role:** Senior Platform Engineer
**Base Model:** Xiaomi MiMo-7B-RL (reasoning-specialized)
**Requested Plan:** MiMo 100T Plan MAX

---

## Project Overview

Code review is the bottleneck. Not CI, not deployment — review. In my team, PRs sit for hours, sometimes days, waiting for a human to read diffs, catch bugs, and rubber-stamp style fixes. The signal-to-noise ratio is brutal: most review comments are things a linter or a pattern-matcher could catch. The ones that matter — subtle logic errors, security antipatterns hiding inside "normal-looking" code — are exactly the ones humans miss when they're tired and skimming.

PRPilot is a multi-agent code review system that runs against any PR and produces structured findings: intent analysis, style violations, and security vulnerabilities. It's not a chatbot wrapped around a diff viewer. It's four specialized agents orchestrated in a pipeline, each responsible for a narrow slice of the review task. The architecture is deliberately boring — no RAG, no vector stores, no "agentic graph orchestration framework." Just focused agents doing focused work, chained together in sequence.

I built PRPilot because I got tired of catching the same class of bugs in post-mortems that should have been caught in review. Hardcoded secrets in billing modules. SQL injection via string concatenation. Command injection through `os.system` calls with unsanitized input. These aren't exotic zero-days — they're the bread and butter of application security failures, and they ship to production every day because human reviewers have finite attention.

## Technical Architecture

PRPilot uses four agents, each with a single responsibility:

**diff_reader** — Parses the raw diff output, identifies changed files, and extracts the modified code with surrounding context. This is the only "dumb" agent in the pipeline — it's pure parsing, no model inference. Fast, deterministic, and it runs in under 0.1 seconds.

**style** — Takes the extracted diff and evaluates it against coding standards: missing docstrings, naming conventions, structural issues. Outputs severity-tagged findings (major/minor) with line-level precision. This agent is where PRPilot catches the small stuff that clutters real reviews.

**security** — The critical agent. Analyzes diffs for vulnerability classes: injection flaws, hardcoded secrets, insecure function calls, authentication gaps. This is where the reasoning capability of the base model matters most. Pattern-matchers (Semgrep, CodeQL) catch known signatures. They miss context-dependent vulnerabilities — a string concatenation that's safe in one function and catastrophic in another depends on understanding what the code is *doing*, not just what it *looks like*.

**synthesizer** — Collapses all per-file findings into a single structured report with an executive summary: what the PR does, what risks it introduces, and what needs to change before merge. Output is deterministic and formatted for direct integration into CI tooling or PR comments.

The pipeline runs linearly. No retries, no backtracking, no "let me think about this for 10 iterations." Total wall-clock time for a single-file review is under 60 seconds on current infrastructure.

## Why MiMo

I chose Xiaomi MiMo as the base model for a specific reason: reasoning depth. The difference between a model that spots `os.system(...)` and one that spots "this `os.system(...)` call takes unsanitized user input and is reachable from an unauthenticated endpoint" is the difference between a noisy linter and an actual reviewer. MiMo's chain-of-thought reasoning allows the security agent to trace data flow through a function, identify taint sources, and flag exploitable paths — not just syntactic patterns.

Standard code completion models are optimized for generating code. MiMo-7B-RL is optimized for *reasoning about code*, which is a fundamentally different task. When PRPilot's security agent encounters a SQL query built via string concatenation, it doesn't just flag "string concatenation in SQL." It evaluates whether the input comes from user-controlled data, whether there's any validation upstream, and whether the function is publicly exposed. That chain of reasoning is what produces actionable findings instead of false positives.

With Plan MAX access, I want to push PRPilot's security agent into harder territory: multi-file analysis (tracking a tainted value across module boundaries), business logic flaws (discount calculations that can be negative, race conditions in payment flows), and dependency-level reasoning (is this library function safe given *this* context of use?). The reasoning headroom that Plan MAX provides is necessary for this — the current 7B model handles single-file analysis well but struggles with cross-file context.

## Proof Material — Baseline Run

The following is a real PRPilot run against a billing module diff, demonstrating the pipeline's end-to-end output:

```
== PRPilot baseline run ==
[  0.05s] diff_reader  billing/discount.py
[  3.58s] style        billing/discount.py
[ 34.90s] security     billing/discount.py
[ 57.84s] synthesizer  1 file(s)

== per-file findings ==
-- billing/discount.py --
intent  : Modifies discount module to change error handling for negative
          prices, adds customer discount lookup and invoice export
          functionality, but introduces multiple security vulnerabilities.
risks   : sql-injection, command-injection, hardcoded-secrets, error-handling
style:
  [major] line 4: Hardcoded secret token ADMIN_TOKEN in source code.
  [major] line 14-18: Public function lookup_customer_discount missing
          docstring and uses vulnerable string concatenation for SQL query.
  [major] line 21-23: Public function export_invoice missing docstring
          and uses insecure os.system with user input, enabling command
          injection.
security:
  [critical/secrets] line 6: Hardcoded secret ADMIN_TOKEN appears to be
          a production payment processing key (PLACEHOLDER_SECRET_KEY), which would
          be exposed in version control and grants full access to the
          billing system.
  [high/injection] line 19: SQL injection via string concatenation of
          unvalidated customer_id in lookup_customer_discount, allowing
          database exfiltration or manipulation.
  [high/injection] line 27: Command injection via unsanitized invoice_id
          and out_dir in export_invoice's os.system call, allowing
          arbitrary code execution on the server.
```

This run caught three distinct vulnerability classes in a single file, with line-level precision and severity classification. The critical finding — a hardcoded production Stripe key — was identified not by regex-matching `PLACEHOLDER_SECRET_KEY` but by reasoning about the variable name, its placement in a billing module, and its likely privilege scope. The total wall time was 57.84 seconds. A human reviewer spending the same amount of time would still be reading the first function.

## Future Work

With Plan MAX, the immediate roadmap:

**CI Integration** — PRPilot runs as a GitHub Actions step. Diff in, structured JSON report out, inline PR comments. Zero human intervention for the first pass; humans only review findings above a configurable severity threshold.

**Custom Rule Engine** — Let teams define domain-specific review rules ("all database calls must use parameterized queries," "no `os.system` anywhere, ever") and have the security agent enforce them with reasoning-backed explanations rather than bare pass/fail.

**Multi-File Context** — The current pipeline reviews files independently. Plan MAX's capacity enables tracing tainted data across module boundaries: input validation in the router layer, SQL construction in the data layer, output in the response layer. This is where most real vulnerabilities live — in the gaps between files.

**Feedback Loop** — Track which findings engineers accept vs. dismiss, and fine-tune the agent prompts to reduce noise over time. The goal is <10% false positive rate on high-severity findings within six months.

## Conclusion

PRPilot exists because code review at scale is an unsolved problem for most teams, and the current solution — "just have senior engineers read everything" — doesn't scale and doesn't catch the things that matter. Xiaomi MiMo's reasoning capabilities are the right foundation for this: not just matching patterns, but understanding *why* a piece of code is dangerous. Plan MAX access gives PRPilot the headroom to move from single-file analysis to the kind of cross-module, context-aware reasoning that separates a toy from a tool engineers actually trust.

The proof is in the output above. The architecture is simple. The model matters. I'd like to push it further.
