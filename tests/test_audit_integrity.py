import json
import tempfile
import unittest
from pathlib import Path

from rusa_ai.audit import AuditLog, AuditIntegrityError


class AuditIntegrityTest(unittest.TestCase):
    def test_chain_verifies_and_detects_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'audit.jsonl'
            a = AuditLog(str(p))
            a.record('start')
            a.record('done')
            self.assertIs(a.verify_chain()['ok'], True)
            rows = p.read_text().splitlines()
            e = json.loads(rows[0])
            e['event'] = 'rewritten'
            rows[0] = json.dumps(e)
            p.write_text('\n'.join(rows) + '\n')
            self.assertIs(a.verify_chain()['ok'], False)
            with self.assertRaises(AuditIntegrityError):
                a.record('after-tamper')


if __name__ == '__main__':
    unittest.main()
