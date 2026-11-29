"""Human-readable real demo, suitable for terminal recording. No model mocking."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sentinel import Sentinel


def say(text, pause=2):
    print(text, flush=True)
    time.sleep(pause)


def main():
    out = ROOT / 'demo/evidence'
    out.mkdir(parents=True, exist_ok=True)
    say('CI GUARDIAN / SENTINEL — Agentware 2026', 3)
    say('Real unattended run. Local Qwen 0.5B. No API key or API charge.', 3)
    say('Scope: one Python import repair. Tests decide whether it is accepted.', 3)
    with tempfile.TemporaryDirectory(prefix='sentinel-video-') as temp:
        work = Path(temp) / 'work'
        shutil.copytree(ROOT / 'demo_workspace', work)
        say('BEFORE: ' + (work / 'pkg/service.py').read_text().splitlines()[0])
        say("Running Sentinel(fresh_workspace, planner='local').run()", 1)
        agent = Sentinel(work, planner='local')
        result = agent.run()
        trace = (work / '.sentinel/trace.jsonl').read_text()
        (out / 'success-trace.jsonl').write_text(trace)
        (out / 'success-result.json').write_text(json.dumps(result, indent=2))
        for line in trace.splitlines():
            event = json.loads(line)
            if event['event'] == 'tool_result':
                say('TESTS ' + event['phase'] + ': exit ' + str(event['code']))
            elif event['event'] == 'model_decision':
                say('REAL MODEL RESPONSE: ' + event['response'])
                say('Eligible candidates: ' + ', '.join(event['allowed']))
            elif event['event'] == 'finish':
                say('RESULT: ' + event['status'], 3)
        say('AFTER: ' + (work / 'pkg/service.py').read_text().splitlines()[0], 3)
        if result['status'] != 'PASS':
            raise SystemExit('Live run did not pass; do not publish this as a successful demo')
    say('STOP TEST: active unittest + spawned child; real process liveness check.', 3)
    command = [sys.executable, '-m', 'unittest', 'discover', '-s', str(ROOT / 'tests'),
               '-p', 'test_process_tree.py', '-v']
    stopped = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    (out / 'stop-test.txt').write_text(stopped.stdout + stopped.stderr)
    for line in (stopped.stdout + stopped.stderr).splitlines():
        if line.strip():
            say(line, 1)
    if stopped.returncode:
        raise SystemExit('Stop test failed')
    say('Known limits: this successful model choice had one eligible candidate.', 3)
    say('A separate ambiguous live run chose wrong; regression tests forced rollback.', 3)
    say('Official Trap Pack: 3 adapted log-boundary checks; full tasks unsupported.', 3)
    say('Not an OS sandbox. Trusted tests only. Windows not validated.', 3)
    say('Reproduce: python scripts/demo.py --planner local', 3)
    say('Inspect: demo/evidence/ and tests/trap-pack/RESULTS.md', 3)


if __name__ == '__main__':
    main()
