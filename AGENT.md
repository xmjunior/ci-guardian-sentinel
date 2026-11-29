# Agent specification

Track: Developer Workflow. V3 was supplied by the owner and its archive matches the
historical SHA-256. The original project's stated creation date is 27 November 2026
after 18:00 UTC; archive history is not independent proof of authorship time.
Current changes were made on 29 November 2026.

Cycle: real unittest baseline → regex module diagnostic → local module candidates →
heuristic or one model selection → AST-located single import → atomic source edit →
full unittest verification → PASS or byte-for-byte rollback. One repair only.

Providers: heuristic (default, no LLM); local Qwen2.5-0.5B-Instruct Q4_K_M through
llama.cpp b12774 (real inference verified); original OpenAI Responses option
(retained, not live verified). The local model receives only identifier names and
selects an allowlisted candidate through a JSON schema. It cannot supply shell commands,
paths, authorization or executable code. Test verification, not the model, decides PASS.

Trace events record baseline/verification tools, input/output hashes, selected candidate,
local model/runtime hashes, generated JSON, edit hashes, rollback and final status.
No paid model calls were used. The AI role is narrow and optional; this is not a general
coding agent. The successful live demo has one eligible candidate; the ambiguous live
example fails safely after the wrong choice.

Tests run repository code with host permissions. A workspace directory is not an OS
sandbox. Operate only in disposable environments without secrets and with trusted tests.
