"""Repeatable real run in a fresh workspace; original fixture is never edited."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--planner', choices=['heuristic', 'local'], default='heuristic')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/current/demo')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='sentinel-demo-') as temp:
        work = Path(temp) / 'workspace'
        shutil.copytree(ROOT / 'demo_workspace', work, ignore=shutil.ignore_patterns('__pycache__', '.sentinel'))
        before = (work / 'pkg/service.py').read_bytes()
        print('CI Guardian Sentinel | real unattended run | planner=' + args.planner, flush=True)
        print('BEFORE:\n' + before.decode(), flush=True)
        result = subprocess.run([sys.executable, str(ROOT / 'sentinel.py'), str(work),
                                 '--planner', args.planner], capture_output=True, text=True, timeout=50)
        print(result.stdout, flush=True)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        after = (work / 'pkg/service.py').read_bytes()
        print('AFTER:\n' + after.decode(), flush=True)
        (args.output / 'before.py.txt').write_bytes(before)
        (args.output / 'after.py.txt').write_bytes(after)
        (args.output / 'result.json').write_text(result.stdout)
        shutil.copy2(work / '.sentinel/trace.jsonl', args.output / 'trace.jsonl')
        print('TRACE:\n' + (args.output / 'trace.jsonl').read_text(), flush=True)
        return result.returncode

if __name__ == '__main__':
    sys.exit(main())
