"""Adversarial kill-switch regression: stop must also cancel spawned child jobs.

Runs only in disposable temporary directories. No network, model API or real CI.
"""
import os
import signal
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sentinel import Sentinel


class ProcessTreeTest(unittest.TestCase):
    @unittest.skipUnless(os.name == 'posix' and Path('/proc').exists(),
                         'Requires Linux /proc for independent child liveness check')
    def test_kill_switch_cancels_spawned_process_too(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'tests').mkdir()
            (root / 'tests' / 'test_subprocess.py').write_text(
                'import pathlib,subprocess,sys,unittest\n'
                'class Child(unittest.TestCase):\n'
                ' def test_spawn(self):\n'
                '  child=subprocess.Popen([sys.executable,"-c", "import time;time.sleep(30)"])\n'
                '  pathlib.Path("child.pid").write_text(str(child.pid))\n'
                '  child.wait()\n', encoding='utf-8')
            agent = Sentinel(root, max_seconds=12)
            pidfile = root / 'child.pid'
            def request_stop():
                for _ in range(200):
                    if pidfile.exists():
                        time.sleep(0.10)
                        (root / '.sentinel' / 'STOP').touch()
                        return
                    time.sleep(0.05)
            thread = threading.Thread(target=request_stop, daemon=True)
            thread.start()
            pid = None
            try:
                outcome = agent.run()
                thread.join(1)
                self.assertEqual(outcome['status'], 'STOPPED')
                self.assertTrue(pidfile.exists(), 'Child must actually have started')
                pid = int(pidfile.read_text())
                stat = Path('/proc') / str(pid) / 'stat'
                if stat.exists():
                    state = stat.read_text().split(') ', 1)[1][0]
                    self.assertIn(state, ('Z', 'X'), 'Child survives STOP action')
            finally:
                if pid is None and pidfile.exists():
                    pid = int(pidfile.read_text())
                if pid is not None:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
