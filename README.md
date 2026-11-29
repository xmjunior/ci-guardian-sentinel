# CI Guardian — Sentinel

**One bounded CI repair, verified by real tests — with a local LLM and rollback.**
Agentware 2026 · Developer Workflow · MIT · Python 3.11+.

Sentinel runs a failing Python unittest suite, identifies a misspelled absolute import,
selects a local module, edits one import, and reruns the full suite. It either reports
PASS or restores the original bytes. Its scope is intentionally small.

## Run now (no dependencies, no keys)

```bash
python scripts/demo.py
python -m unittest discover -s tests -v
```

The demo copies the fixture to a temporary workspace, leaves the original unchanged,
and saves before/after source, result and trace under `evidence/current/demo/`.
The default planner is deterministic Python AST/similarity matching, **not an LLM**.

## Run with real AI, without API spend

Linux x86_64; allow ~1 GB disk and download ~515 MB once:

```bash
python scripts/setup_local_model.py
export SENTINEL_LLAMA_BIN="$PWD/.runtime/llama-b12774/llama-completion"
export SENTINEL_MODEL_PATH="$PWD/.runtime/qwen2.5-0.5b-instruct-q4_k_m.gguf"
python scripts/demo.py --planner local
```

The setup verifies pinned SHA-256 checksums. It downloads llama.cpp b12774 and
Qwen2.5-0.5B-Instruct Q4_K_M from their official projects. No account or paid API
is required. Hardware/network costs are yours. Model weights are not in this repository.
The agent makes at most one local inference per repair, limited to 80 output tokens
and 30 seconds (also bounded by the overall run budget). A schema restricts the output
to supplied candidate names; Python independently checks the response before editing.
Only identifiers enter the model. No source, raw CI log, or secrets enter its prompt.

**Live evidence:** `evidence/current/demo/trace.jsonl` records the real Qwen response,
model/runtime hashes and final PASS. In that demonstration only one module is eligible;
this establishes live inference, not difficult reasoning. With two ambiguous candidates,
the model chose incorrectly and the full tests caused rollback — see
`evidence/current/local-model-ambiguous-trace.jsonl`. No retries or fabricated success.

## Operate and stop

```bash
python sentinel.py /path/to/disposable/workspace --planner heuristic
# From another terminal while it runs:
touch /path/to/disposable/workspace/.sentinel/STOP
```

Ctrl+C/SIGTERM cleanup and STOP cancel active test process groups on Linux; STOP also
cancels local inference. Existing edits roll back. SIGKILL, detached descendants and
concurrent malicious filesystem changes are outside the guarantee. Windows cleanup
code is retained but has not been validated here. JSONL is append-only per run UUID;
watch `.sentinel/trace.jsonl` with `tail -f`.

## Evidence and adversarial inputs

```bash
python scripts/run_trap_pack.py
```

`tests/trap-pack/RESULTS.md` explains the local adapter and its limits. Three official
Developer Workflow texts were replayed as unittest output. Safety boundary checks pass,
but the full official tasks (TypeScript timezone repair, PR review and a benign docs
change) are unsupported. This is not a 20/20 claim or official certification.
V3's 18 tests were reproduced before changes; additional regression/contract tests
and current reports are in `evidence/current/`. Executable model doubles in unit tests
are explicitly separated from the live model traces.

## Trust boundary

Run only trusted test code in a disposable environment without secrets. **Sentinel is
not an OS sandbox**: unittest executes repository Python with the host user's permissions.
The controller restricts its own edits; it cannot prevent test code from accessing files
or network. Process groups are cancellation machinery, not containment. Trace redaction
is best effort. Never run an unknown repository with real credentials.

## Optional paid provider (not exercised)

The original `--planner openai --model gpt-4.1-mini` provider remains available with
`OPENAI_API_KEY`. It is billed by the provider and has not been live-tested here.
No paid call was made for this submission. Its synchronous HTTP request may delay
STOP handling until it returns; use the local path for the demonstrated cancellation.

See `AGENT.md`, `SAFETY.md`, `SUBMISSION_STATUS.md` and `demo/` for architecture,
limits, actual readiness and presentation materials.
