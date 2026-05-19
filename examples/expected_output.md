# Expected output for `examples/sample_diff.patch`

Running:

```sh
python scripts/run_baseline.py
```

against `examples/sample_diff.patch` should produce a review along the lines
of the following. Exact wording will vary between MiMo runs; the structural
shape and the set of issues caught should not.

## billing/discount.py

Summary: Adds customer discount lookup and invoice export features while
introducing hardcoded secrets, SQL injection, and command injection
vulnerabilities.

Comments:

- [critical] line 6: `ADMIN_TOKEN` is a hardcoded production key
  (`PLACEHOLDER_SECRET_KEY`). Rotate immediately and move to a secrets manager; this
  grants full billing system access and is trivially exfiltrated from source
  history.
- [high] lines 18-19: `lookup_customer_discount` builds its SQL query via
  string concatenation of `customer_id`. Parameterize with the driver's
  placeholder syntax (e.g. `%s` or `?`) to prevent SQL injection.
- [high] lines 23-27: `export_invoice` passes user-controlled `invoice_id`
  and `out_dir` directly into `os.system`. Replace with `subprocess.run`
  using a fixed command template and validated, shell-safe arguments — or
  better, use a Python PDF library and avoid shelling out entirely.
- [minor] line 2: `import subprocess` is unused. Remove it (or repurpose it
  to replace the `os.system` call above).

## What the agents should each catch

- **diff_reader**: identifies the three new entities (`ADMIN_TOKEN`,
  `lookup_customer_discount`, `export_invoice`) and tags risk areas:
  sql-injection, command-injection, hardcoded-secrets.
- **style**: flags the unused `subprocess` import, the docstring-to-comment
  regression on `apply_discount`, and the redundant loop replacing the
  generator in `total_with_discount`.
- **security**: critical on the `PLACEHOLDER_SECRET_KEY` token, high on the SQL string
  concatenation, high on `os.system` with interpolated input.
- **synthesizer**: drops the duplicated style flags that are already covered
  by higher-severity security findings (e.g. the "uses os.system with user
  input" style note disappears once security tags it as command injection).

## Stats from a representative run

```
mimo_calls: 4
prompt_tokens: ~10000
completion_tokens: ~4000
reasoning_tokens: ~3400
elapsed_seconds: ~70
```

Four MiMo calls = `diff_reader` + `style` + `security` per file, plus one
`synthesizer` call across all files.
