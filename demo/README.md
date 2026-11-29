# Actual terminal demonstration

`sentinel-demo.mp4` is a rendered terminal recording of a real execution of
`python scripts/video_run.py`, with original timestamps from `terminal-events.json`.
It is not an OS desktop screencast and has no audio. No successful model outputs or
results are hardcoded. The script executes Sentinel with actual local Qwen weights,
then runs a real child-process stop test. Evidence is in `demo/evidence/`.

The display retains the actual console timing; text is wrapped for readability.
Duration is under one minute. The run is unattended after the initial trigger.
The successful run has one eligible module. Ambiguous-choice failure, rollback,
local-model cancellation and deadline results are in `evidence/current/live-validation/`.

To reproduce the live terminal (no video dependencies): configure the local model as
in README, then run `python scripts/video_run.py`.
