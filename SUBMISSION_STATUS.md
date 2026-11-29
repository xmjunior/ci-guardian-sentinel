# Candidate status — 29 November 2026

Local candidate prepared; publication and official submission require owner authorization.

- Original V3 SHA-256 matched: d78b085269af0b1581ce89ff6656bf5f8a3d4dfcf7467311b681db3ff06ded78.
- Baseline: 18/18 real Linux tests reproduced. Current: 23/23, 4.029 seconds.
- Real local model integration: normal repair PASS; wrong ambiguous choice caught with
  rollback; STOP during actual inference; deadline during actual inference. Four
  integration assertions passed. The ambiguous repair itself did not pass.
- Trap Pack downloaded from official browser link; three Developer Workflow inputs
  adapted to log-boundary tests. Full tasks unsupported; no official certification.
- Demo: real terminal recording with exact trace artifacts, under 3 minutes.
- MIT license, README, AGENT, SAFETY, .env.example and workflow present.
- Public repository/video URLs still pending publication; anonymous access not yet tested.
- Official form inspected and partially prepared; not submitted. No confirmation receipt.
- Code timing: V3's original documentation states post-kickoff creation. Owner must be
  able to attest that assertion; these local tests do not establish historical authorship.

## Changes from V3

Adds optional offline local LLM selection and cancellable inference; keeps deterministic
and original OpenAI providers. Adds a signing-key trace-redaction regression fix, live
model evidence, official-input boundary adapter, repeatable demos and clear trust limits.

## Lessons retained

1. Original ZIP recovery required a new user upload. Keep a durable copy plus inventory
   and verify round-trip SHA-256; local workspace copies alone do not fulfill that goal.
2. Early flushed CI output revealed SIGNING_KEY in the trace; buffered output hid it.
3. First redaction fix slowed the existing 200 KB output test; adding a word boundary
   removed repeated regex starts. Interrupted test output is retained. Equivalent full
   regression suite now passes. Never accept redaction improvements without large logs.
4. llama.cpp --log-disable suppressed generated stdout in this release. Removed that
   flag; stderr remains separate. Retain actual failed and successful traces.
5. A valid model JSON response can still select the wrong module. Full tests and rollback
   remain mandatory; model confidence is not evidence of a correct repair.

Remaining limits: narrow Python-only repair; no malicious-code containment; Windows not
validated; heuristic redaction; uninterruptible SIGKILL; no general reliability score.
