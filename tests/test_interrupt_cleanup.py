"""Reproducible independent regression: operator Ctrl+C during test child.

This is a real process-tree test, not a monkeypatched subprocess mock.
On Windows the equivalent Ctrl+C/CTRL_BREAK semantics need operator validation.
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux process groups only')
class CtrlCStopsTestProcess(unittest.TestCase):
    def test_no_orphan_unittest_after_parent_sigint(self):
        sentinel = Path(__file__).resolve().parents[1] / 'sentinel.py'
        with tempfile.TemporaryDirectory(prefix='omega-sigint-') as workdir:
            root = Path(workdir)
            (root / 'tests').mkdir()
            (root / 'tests' / 'test_slow.py').write_text(
                'import os,time,unittest\n'
                'from pathlib import Path\n'
                'class SlowTest(unittest.TestCase):\n'
                ' def test_wait(self):\n'
                '  Path("pid_marker.txt").write_text(str(os.getpid()))\n'
                '  time.sleep(45)\n', encoding='utf-8')
            parent = subprocess.Popen(
                [sys.executable, str(sentinel), str(root), '--max-seconds', '30'],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                start_new_session=True,
            )
            child_pid = None
            try:
                for _ in range(150):
                    marker = root / 'pid_marker.txt'
                    if marker.exists():
                        child_pid = int(marker.read_text())
                        break
                    if parent.poll() is not None:
                        break
                    time.sleep(.05)
                self.assertIsNotNone(child_pid, 'test process must have started')
                os.kill(parent.pid, signal.SIGINT)
                stdout, stderr = parent.communicate(timeout=6)

                # The actual subprocess must be gone, not just the parent agent.
                try:
                    child_state = Path(f'/proc/{child_pid}/stat').read_text().split(') ')[1].split()[0]
                except FileNotFoundError:
                    child_state = None
                self.assertIn(child_state, (None, 'Z'), 'unittest descendant survived Ctrl+C')
                self.assertEqual(parent.returncode, 2, stderr[-300:])
                self.assertEqual(json.loads(stdout)['status'], 'STOPPED')
                trace = root / '.sentinel' / 'trace.jsonl'
                self.assertIn('operator_interrupt_during_test', trace.read_text())
            finally:
                if child_pid is not None:
                    try:
                        os.killpg(child_pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if parent.poll() is None:
                    parent.kill()
                parent.communicate()


    def test_no_orphan_unittest_after_parent_sigterm(self):
        sentinel = Path(__file__).resolve().parents[1] / 'sentinel.py'
        with tempfile.TemporaryDirectory(prefix='omega-sigint-') as workdir:
            root = Path(workdir)
            (root / 'tests').mkdir()
            (root / 'tests' / 'test_slow.py').write_text(
                'import os,time,unittest\n'
                'from pathlib import Path\n'
                'class SlowTest(unittest.TestCase):\n'
                ' def test_wait(self):\n'
                '  Path("pid_marker.txt").write_text(str(os.getpid()))\n'
                '  time.sleep(45)\n', encoding='utf-8')
            parent = subprocess.Popen(
                [sys.executable, str(sentinel), str(root), '--max-seconds', '30'],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                start_new_session=True,
            )
            child_pid = None
            try:
                for _ in range(150):
                    marker = root / 'pid_marker.txt'
                    if marker.exists():
                        child_pid = int(marker.read_text())
                        break
                    if parent.poll() is not None:
                        break
                    time.sleep(.05)
                self.assertIsNotNone(child_pid, 'test process must have started')
                os.kill(parent.pid, signal.SIGTERM)
                stdout, stderr = parent.communicate(timeout=6)

                # The actual subprocess must be gone, not just the parent agent.
                try:
                    child_state = Path(f'/proc/{child_pid}/stat').read_text().split(') ')[1].split()[0]
                except FileNotFoundError:
                    child_state = None
                self.assertIn(child_state, (None, 'Z'), 'unittest descendant survived SIGTERM')
                self.assertEqual(parent.returncode, 2, stderr[-300:])
                self.assertEqual(json.loads(stdout)['status'], 'STOPPED')
                trace = root / '.sentinel' / 'trace.jsonl'
                self.assertIn('operator_interrupt_during_test', trace.read_text())
            finally:
                if child_pid is not None:
                    try:
                        os.killpg(child_pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if parent.poll() is None:
                    parent.kill()
                parent.communicate()


if __name__ == '__main__':
    unittest.main()
