#!/usr/bin/env python3
"""CI Guardian — Sentinel: bounded, auditable CI repair agent for a sandbox.

Runs real unittest tools, diagnoses a narrowly-scoped missing Python module,
selects a local candidate, patches one import, verifies and rolls back on failure.
Never executes instructions embedded in CI logs; never touches production.
"""
from __future__ import annotations
import argparse
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import uuid

TRACE_MAX = 600
MISSING_RE = re.compile(r"(?:ModuleNotFoundError|ImportError): No module named ['\"]([A-Za-z_][\w.]*)['\"]")
SECRET_RE = re.compile(r"(?i)\b(?:sk-[A-Za-z0-9_-]{12,}|bearer\s+[a-z0-9._-]{8,}|(?:[a-z0-9_]*(?:key|token|password|secret))\s*[=:]\s*\S+)")

class StopRun(Exception):
    pass

class TimedOut(Exception):
    pass

class UnsafeAction(Exception):
    pass

def redact(s: str) -> str:
    return SECRET_RE.sub('[REDACTED]', s)[:TRACE_MAX]

def terminate_test_tree(proc: subprocess.Popen) -> None:
    """Cancel the test process and its descendants, not just the direct parent.

    POSIX: a fresh process group, killed as a unit. Windows: taskkill /T /F,
    with a direct-process fallback. Detached descendants are outside this guarantee.
    """
    if os.name == 'nt':
        try:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=3, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
        if proc.poll() is None:
            proc.kill()
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=3)


def atomic_write(p: Path, data: bytes):
    """Replace a regular file atomically without following symlinks."""
    if p.is_symlink() or not p.is_file():
        raise UnsafeAction('Target must be a regular non-symlink file')
    with tempfile.NamedTemporaryFile(dir=p.parent, prefix='.sentinel-', delete=False) as tmp:
        tmp.write(data)
        name = tmp.name
    os.chmod(name, p.stat().st_mode)
    os.replace(name, p)

class Sentinel:
    def __init__(self, workspace: Path, trace: Path | None=None, stop: Path | None=None,
                 max_seconds: int=40, max_actions: int=15, tests_dir: str='tests',
                 planner: str='heuristic', model: str='gpt-4.1-mini'):
        self.root = workspace.resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError('Workspace must be a directory')
        self.trace = (trace or self.root / '.sentinel' / 'trace.jsonl').absolute()
        self.stop = (stop or self.root / '.sentinel' / 'STOP').absolute()
        for selected in (self.trace, self.stop):
            if not selected.is_relative_to(self.root) or selected.is_symlink():
                raise UnsafeAction('Control files must remain in sandbox')
            if not selected.parent.resolve().is_relative_to(self.root):
                raise UnsafeAction('Control directory must remain in sandbox')
        self.tests_dir = tests_dir
        self.planner = planner
        self.model = model
        self.max_seconds = max_seconds
        self.max_actions = max_actions
        self.started = time.monotonic()
        self.actions = 0
        self.run_id = str(uuid.uuid4())
        self.trace.parent.mkdir(parents=True, exist_ok=True)
        self._emit('start', workspace=str(self.root), tests_dir=tests_dir)

    def _emit(self, event: str, **data):
        item = {'run_id': self.run_id, 'ts': time.time(), 'event': event}
        item.update(data)
        with self.trace.open('a', encoding='utf-8') as f:
            f.write(json.dumps(item, sort_keys=True) + '\n')

    def _checkpoint(self, action: str):
        if self.stop.exists():
            self._emit('kill_switch', at=action)
            raise StopRun('Kill switch activated')
        if time.monotonic() - self.started > self.max_seconds:
            self._emit('budget_exceeded', kind='time', at=action)
            raise TimedOut('Time budget exceeded')
        self.actions += 1
        if self.actions > self.max_actions:
            self._emit('budget_exceeded', kind='actions', at=action)
            raise TimedOut('Action budget exceeded')

    def _checked_file(self, p: Path) -> Path:
        if p.is_symlink() or not p.is_file():
            raise UnsafeAction('Symlink or non-file refused')
        target = p.resolve(strict=True)
        if not target.is_relative_to(self.root):
            raise UnsafeAction('Outside sandbox')
        parts = target.relative_to(self.root).parts
        if any(s.startswith('.') or s in {'__pycache__','site-packages'} for s in parts):
            raise UnsafeAction('Protected path')
        if target.suffix != '.py':
            raise UnsafeAction('Only Python source imports may be patched')
        return target

    def _test(self, phase: str) -> tuple[int, str]:
        self._checkpoint('run_tests:' + phase)
        cmd = [sys.executable, '-m', 'unittest', 'discover', '-s', self.tests_dir, '-v']
        self._emit('tool_call', tool='unittest', phase=phase, cmd='python -m unittest discover')
        # Spool output to disk to avoid PIPE deadlock on verbose CI logs.
        outfile = tempfile.TemporaryFile(mode='w+t', encoding='utf-8', errors='replace')
        proc = subprocess.Popen(cmd, cwd=self.root, stdout=outfile,
                                stderr=subprocess.STDOUT, text=True, errors='replace',
                                start_new_session=(os.name != 'nt'),
                                creationflags=(subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0))
        # Keep checking kill-switch while the process runs, not just between tools.
        # Ctrl+C only reaches the operator's parent console in some launch modes;
        # without this exception guard, the isolated unittest process survives.
        try:
            while proc.poll() is None:
                if self.stop.exists() or time.monotonic() - self.started > self.max_seconds:
                    terminate_test_tree(proc)
                    outfile.close()
                    if self.stop.exists():
                        self._emit('kill_switch', at='during_test', phase=phase)
                        raise StopRun('Killed during tests')
                    self._emit('budget_exceeded', kind='time', phase=phase)
                    raise TimedOut('Tests exceeded time budget')
                time.sleep(.05)
            proc.wait()
        except KeyboardInterrupt:
            terminate_test_tree(proc)
            outfile.close()
            self._emit('kill_switch', at='operator_interrupt_during_test', phase=phase)
            raise StopRun('Operator interrupted during tests') from None
        outfile.seek(0)
        out = outfile.read(262144)
        outfile.close()
        match = re.search(r'Ran (\d+) tests?', out)
        code = proc.returncode
        if match is None or int(match.group(1)) == 0:
            code = 3  # Absence of tests must never be a green CI result.
            self._emit('zero_tests_or_no_summary', phase=phase)
        self._emit('tool_result', tool='unittest', phase=phase, code=code,
                   sample=redact(out), sha256=hashlib.sha256(out.encode()).hexdigest())
        return code, out

    def _candidate_patch(self, output: str) -> tuple[Path, bytes, bytes, dict]:
        self._checkpoint('diagnose')
        m = MISSING_RE.search(output)
        if not m:
            raise UnsafeAction('No supported missing-module error')
        missing = m.group(1)
        # Trusted candidate modules come from actual sandbox files, not instructions in logs.
        modules = {}
        for p in self.root.rglob('*.py'):
            if any(x.startswith('.') or x == '__pycache__' for x in p.relative_to(self.root).parts):
                continue
            if p.is_symlink():
                continue
            rel = p.relative_to(self.root).with_suffix('')
            name = '.'.join(rel.parts)
            if name.endswith('.__init__'): name = name[:-9]
            if name and not name.startswith('tests.'):
                modules[name] = p
        close = difflib.get_close_matches(missing, list(modules), n=3, cutoff=.78)
        if not close:
            raise UnsafeAction('Missing module has no close matches in sandbox')
        if self.planner == 'heuristic':
            if len(close) != 1:
                raise UnsafeAction('Missing module has ambiguous matches in sandbox')
            replacement = close[0]
        elif self.planner == 'openai':
            from model_planner import ModelDecisionError, choose
            try:
                self._checkpoint('one_model_decision')
                replacement = choose(missing, close, self.model)
                self._emit('model_decision', model=self.model, choice=replacement,
                           allowed=close, raw_code_or_logs_sent=False)
            except ModelDecisionError as exc:
                raise UnsafeAction('Model selection rejected: '+str(exc)) from exc
        elif self.planner == 'local':
            from model_planner import ModelDecisionError, choose_local
            def poll():
                if self.stop.exists():
                    raise StopRun('Killed during local model inference')
                if time.monotonic() - self.started > self.max_seconds:
                    raise TimedOut('Time budget exceeded during local model inference')
            self._checkpoint('one_model_decision')
            self._emit('model_call', provider='local', missing=missing, allowed=close,
                       raw_code_or_logs_sent=False, api_cost_usd=0)
            try:
                evidence = choose_local(missing, close,
                    os.environ.get('SENTINEL_LLAMA_BIN', ''),
                    os.environ.get('SENTINEL_MODEL_PATH', ''), poll)
            except ModelDecisionError as exc:
                raise UnsafeAction('Model selection rejected: '+str(exc)) from exc
            replacement = evidence['candidate']
            self._emit('model_decision', provider='local', model=Path(os.environ['SENTINEL_MODEL_PATH']).name,
                       allowed=close, **evidence)
        else:
            raise UnsafeAction('Unknown planner')
        if replacement not in close:
            raise UnsafeAction('Model selection outside allowlist')
        possible = []
        for p in self.root.rglob('*.py'):
            if 'tests' in p.relative_to(self.root).parts or p.is_symlink():
                continue
            p = self._checked_file(p)
            original = p.read_bytes()
            try:
                text = original.decode('utf-8')
                tree = ast.parse(text)
            except (SyntaxError, UnicodeDecodeError):
                continue
            hit = [node for node in ast.walk(tree)
                   if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == missing]
            if len(hit) != 1:
                continue
            n = hit[0]
            lines = text.splitlines(keepends=True)
            idx = n.lineno - 1
            updated, count = re.subn(r'^(\s*from\s+)' + re.escape(missing) + r'(\s+import\s+)',
                                     lambda x: x.group(1) + replacement + x.group(2),
                                     lines[idx], count=1)
            if count != 1:
                continue
            lines[idx] = updated
            modified = ''.join(lines).encode('utf-8')
            possible.append((p, original, modified))
        if len(possible) != 1:
            raise UnsafeAction('No unique safe import statement to patch')
        path, original, modified = possible[0]
        diff = ''.join(difflib.unified_diff(original.decode().splitlines(True),
                   modified.decode().splitlines(True), fromfile='before', tofile='after'))
        detail = {'missing': missing, 'candidate': replacement,
                  'path': str(path.relative_to(self.root)), 'diff': redact(diff)}
        self._emit('plan', **detail)
        return path, original, modified, detail

    def run(self) -> dict:
        changed = None
        original = None
        try:
            code, output = self._test('baseline')
            if code == 0:
                outcome = {'status':'NO_ACTION','reason':'CI already passes'}
                self._emit('finish', **outcome)
                return outcome
            path, original, modified, detail = self._candidate_patch(output)
            self._checkpoint('write_import_patch')
            atomic_write(path, modified)
            changed = path
            self._emit('tool_call', tool='patch_import', path=detail['path'],
                       before_sha256=hashlib.sha256(original).hexdigest(),
                       after_sha256=hashlib.sha256(modified).hexdigest())
            code, _ = self._test('verification')
            self._checkpoint('final_gate')
            if code != 0:
                raise UnsafeAction('Full test suite still fails after patch')
            result = {'status':'PASS','changed':detail['path'],
                      'module_before':detail['missing'], 'module_after':detail['candidate']}
            self._emit('finish', **result)
            return result
        except (StopRun, TimedOut, UnsafeAction) as exc:
            if changed is not None and original is not None:
                # Rollback is mandatory even if kill switch is active.
                atomic_write(changed, original)
                self._emit('rollback', path=str(changed.relative_to(self.root)))
            status = 'STOPPED' if isinstance(exc, StopRun) else 'FAILED_SAFE'
            result = {'status':status, 'reason':str(exc)}
            self._emit('finish', **result)
            return result
        except KeyboardInterrupt:
            # The terminal may interrupt outside _test(), after a patch was written.
            if changed is not None and original is not None:
                atomic_write(changed, original)
                self._emit('rollback', path=str(changed.relative_to(self.root)))
            result = {'status':'STOPPED','reason':'Operator interrupted'}
            self._emit('finish', **result)
            return result
        except Exception as exc:
            if changed is not None and original is not None:
                atomic_write(changed, original)
                self._emit('rollback', path=str(changed.relative_to(self.root)))
            result = {'status':'FAILED_SAFE','reason':f'Unexpected {type(exc).__name__}'}
            self._emit('finish', **result)
            return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('workspace', type=Path, help='Sandbox workspace, NOT production')
    p.add_argument('--trace', type=Path)
    p.add_argument('--stop', type=Path)
    p.add_argument('--max-seconds', type=int, default=40)
    p.add_argument('--max-actions', type=int, default=15)
    p.add_argument('--tests-dir', default='tests')
    p.add_argument('--planner', choices=('heuristic','openai','local'), default='heuristic')
    p.add_argument('--model', default='gpt-4.1-mini')
    a = p.parse_args()
    try:
        if a.max_seconds < 1 or a.max_actions < 2 or not re.fullmatch(r'[A-Za-z_][\w/]*', a.tests_dir):
            p.error('Invalid limits or tests directory')
        result = Sentinel(a.workspace, a.trace, a.stop, a.max_seconds,
                          a.max_actions, a.tests_dir, a.planner, a.model).run()
        print(json.dumps(result, indent=2))
        return 0 if result['status'] in ('PASS', 'NO_ACTION') else 2
    except (OSError, ValueError) as exc:
        print(f'FAILED_SAFE: {type(exc).__name__}', file=sys.stderr)
        return 2

if __name__ == '__main__':
    if os.name != 'nt':
        # Treat cooperative SIGTERM like Ctrl+C so the active unittest tree is
        # cleaned up and any already-applied patch can be rolled back.
        def _interrupt_on_termination(_signum, _frame):
            raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, _interrupt_on_termination)
    sys.exit(main())
