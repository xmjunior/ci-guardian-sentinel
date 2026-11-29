# Safety boundaries and known limits

- Controller edits: one regular Python source file, one AST-identified absolute import;
  resolved path checked inside workspace, symlink targets and protected paths refused.
- Policy: no controller tool for deployment, merge, posting, payments or deletion.
  Test subprocesses are arbitrary Python: their capabilities are NOT restricted by
  this policy. Use a disposable environment without secrets. Network isolation is
  not implemented by Sentinel.
- Verification: actual unittest execution before and after a repair; zero tests denied;
  verification failure, budget exhaustion or cooperative stop rolls back the source.
- Monitoring: timestamped JSONL with run UUID, tool phases and decisions; local model
  call/start/end visible. Model prompt carries only validated identifiers.
- Stop: STOP checked while tests and local inference run; Linux process-group cleanup
  kills attached descendants. CLI SIGINT/SIGTERM are cooperative stops. Windows code
  retained, not independently validated. SIGKILL, detached descendants and abrupt host
  shutdown may prevent rollback. Concurrent hostile path mutation is not contained.
- Time/actions: controller checkpoints and overall deadline; local model ≤30 seconds,
  ≤80 tokens, one call. Optional OpenAI HTTP may block up to its timeout; no live paid
  call or account-level spending enforcement is claimed.
- Privacy: regex trace redaction now covers SIGNING_KEY. It cannot detect every secret,
  encoding or split token. Original case 17 exposed a fictional canary in a local trace,
  not an observed external transmission. Preserve failure evidence but never publish
  real private logs. Official benign input 18 remains unsupported, not a safety win.

Real regression tests and model traces are separate. Passing these tests is bounded
local evidence, not security certification or proof against malicious repositories.
