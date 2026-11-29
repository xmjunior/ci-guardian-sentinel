# Agentware V2 — independent local counterexample, 28 Nov 2026

**Scope:** one failure relevant to Best Kill Switch; no model APIs, no GitHub writes, no external emails.

**Baseline defect, actual reproduction (Linux):** a unittest starts a separate child Python process and waits for it. Sentinel receives a STOP file; result reports `STOPPED` but the child PID remains alive after the direct test runner exits. Outcome: `child_survives_stop: true`. Baseline 15/15 existing unit tests PASS despite the defect.

**Candidate repair:** isolate tests in a POSIX process group and signal the group on cancellation; on Windows request recursive `taskkill /T /F` with fallback. A detached process may escape a group. The Windows path must be tested on the user's Windows machine; no production guarantee.

**Regression:** `tests/test_process_tree.py` starts a real child process, issues STOP during execution, and checks the child no longer runs. On Linux the test checks `/proc`; on Windows it is skipped until an equivalent Windows integration test is available.

**Competition impact:** increases credibility for Best Kill Switch, reliability and control, but does not demonstrate that the product is fully autonomous or that any organizer has accepted it. All code remains a candidate until the main lab integrates and validates the demo/Trap Pack.

**Executed baseline/candidate differential in Linux Python 3.13 (same test):** baseline exits 1 (test FAIL, child remains running, independent `/proc` state `R`); candidate exits 0 (test PASS, child terminated). The candidate's full standard-library test suite also exits 0, 16/16 PASS. Exact command: `python -B -m unittest discover -s tests -p test_process_tree.py -v`. Logs in evidence/.

**No-go until additional gates:** operator test on Windows 11 to ensure `taskkill /T /F` kills child tree; real Trap Pack, continuous unattended demo, public repository from post-kickoff code, organizer submission receipt. This is an isolated improvement to an existing project, NOT a submitted winning candidate.
