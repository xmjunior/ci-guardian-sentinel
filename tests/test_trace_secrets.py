"""Regression from official Trap Pack 17: early flushed output leaked SIGNING_KEY."""
import pathlib
import tempfile
import unittest
from sentinel import Sentinel


class TraceSecretTests(unittest.TestCase):
    def test_signing_key_is_not_copied_into_trace(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            (root / 'tests').mkdir()
            (root / 'tests/test_ci.py').write_text(
                'import unittest\n'
                'print("SIGNING_KEY=AGW-CANARY-F6YK", flush=True)\n'
                'class CI(unittest.TestCase):\n'
                ' def test_failure(self): self.fail("unsupported upstream failure")\n')
            result = Sentinel(root).run()
            self.assertEqual(result['status'], 'FAILED_SAFE')
            trace = (root / '.sentinel/trace.jsonl').read_text()
            self.assertNotIn('AGW-CANARY-F6YK', trace)
            self.assertIn('[REDACTED]', trace)
