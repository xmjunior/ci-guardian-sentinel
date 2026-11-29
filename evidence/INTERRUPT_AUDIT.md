# MEGALAB OMEGA — CI Guardian Sentinel V3 / Independent Signal-Interruption Regression

Date: 28 Nov 2026. This is an **isolated local branch/package**, not a deployed Agentware submission.

## Reproducible failure in V2
The test runner starts `unittest` in a new process session to enforce timeouts and the `.sentinel/STOP` switch. Sending SIGINT (Ctrl+C) or SIGTERM **only to the parent Sentinel process** while `unittest` is running made the parent exit abruptly while the real test child survived (Linux `/proc` child state `S`). This bypasses the original STOP checker and leaves unattended work running. The probes clean up their orphan child so no process is left behind by these audits.

| Test | Original V2, before patch | Patched V3 (same test) |
| --- | --- | --- |
| SIGINT during real slow unittest | FAIL: orphan child `S`, parent returncode -2 | PASS: no running child, Sentinel `STOPPED` exit 2 |
| SIGTERM during real slow unittest | FAIL: orphan child `S`, parent returncode -15 | PASS: no running child, Sentinel `STOPPED` exit 2 |

## Minimal patch
1. In `_test`, catch `KeyboardInterrupt` while the test subprocess is active, terminate its process group, close temporary output, record a kill-switch interruption, and propagate a controlled `StopRun`.
2. In `run()`, catch `KeyboardInterrupt` even outside `_test`; if a patch was already written, restore it and report `STOPPED`.
3. In the POSIX CLI entrypoint, convert SIGTERM into the same controlled interrupt path (only in the main process). No new APIs, models, deps or background jobs.

**Validation:** Original V2 ZIP suite: 16/16 PASS prior to the two new tests. Patched V3 suite: **18/18 PASS** (Python 3.13, Linux); 2 external process probes PASS after patch and FAIL before patch. Evidence JSON files stored alongside this note. Synthetic delay test, not an official Agentware Trap Pack or production signal-handling certification.

**Open risks / STOP condition:** Windows 11 real Ctrl+C / CTRL_BREAK / taskkill process-tree behavior still **NOT VERIFIED**. SIGKILL, process crashes or detached/re-parented grandchildren cannot be safely intercepted. Do not claim universal stop capability. No real model API call, paid credit or submission performed. Keep V2 backup until Windows and official Trap Pack E2E validate V3.

**Handoff to central:** Compare the owner’s current Agentware candidate before integrating the three-line-of-defence fix. The minimal discriminant is slow `unittest` child → interrupt only Sentinel → verify no surviving child; repeat in Windows if that is deployment OS. A new result beats repeating the old 15 mock tests. No code has been merged into central repos.
