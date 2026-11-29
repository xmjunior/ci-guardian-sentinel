"""Process/contract tests with explicit executable doubles, not live LLM evidence."""
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from model_planner import choose_local, ModelDecisionError
from sentinel import StopRun, Sentinel


@unittest.skipUnless(os.name == 'posix', 'Executable doubles require POSIX')
class LocalPlannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.binary = self.root / 'model-double'
        self.weights = self.root / 'dummy.gguf'
        self.weights.write_text('TEST DOUBLE, NOT MODEL WEIGHTS')

    def executable(self, body):
        import sys
        self.binary.write_text('#!' + sys.executable + '\n' + body)
        self.binary.chmod(0o700)

    def test_outside_allowlist_is_rejected(self):
        self.executable('print(\'{"candidate":"outside.module"}\')\n')
        with self.assertRaises(ModelDecisionError):
            choose_local('pkg.missing', ['pkg.module'], self.binary, self.weights, lambda: None)

    def test_extra_fields_are_rejected(self):
        self.executable('print(\'{"candidate":"pkg.module","shell":"delete"}\')\n')
        with self.assertRaises(ModelDecisionError):
            choose_local('pkg.missing', ['pkg.module'], self.binary, self.weights, lambda: None)

    def test_stop_kills_actual_model_process(self):
        marker = self.root / 'pid'
        self.executable('import os,time\nfrom pathlib import Path\nPath(' + repr(str(marker)) +
                        ').write_text(str(os.getpid()))\ntime.sleep(20)\n')
        def poll():
            if marker.exists():
                raise StopRun('Operator stopped model')
        with self.assertRaises(StopRun):
            choose_local('pkg.missing', ['pkg.module'], self.binary, self.weights, poll)
        with self.assertRaises(ProcessLookupError):
            os.kill(int(marker.read_text()), 0)

    def test_failed_process_never_becomes_decision(self):
        self.executable('import sys\nprint(\'{"candidate":"pkg.module"}\')\nsys.exit(1)\n')
        with self.assertRaises(ModelDecisionError):
            choose_local('pkg.missing', ['pkg.module'], self.binary, self.weights, lambda: None)
