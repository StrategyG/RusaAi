import json, os, tempfile, unittest
from rusa_ai.audit import AuditLog
from rusa_ai.hybrid import HybridOrchestrator, BigModelHTTP

class FakeBig:
    def __init__(self): self.calls = 0; self.prompt = ""
    def generate(self, prompt, max_tokens=1024, temperature=0.0):
        self.calls += 1; self.prompt = prompt
        return json.dumps({"answer": "Hasil finishing", "reasoning_summary": "ringkas",
                           "risks": ["risiko"], "next_steps": ["langkah"]})

class TestHybrid(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.audit = AuditLog(os.path.join(self.tmp, "audit.jsonl"))
    def test_simple_stays_local(self):
        big = FakeBig(); o = HybridOrchestrator(big_model=big, audit=self.audit)
        r = o.finish("cek health", local_draft="ok")
        self.assertEqual(r["status"], "completed_local"); self.assertEqual(big.calls, 0)
    def test_complex_uses_big_model_once(self):
        big = FakeBig(); o = HybridOrchestrator(big_model=big, audit=self.audit)
        r = o.finish("analisis arsitektur dan strategi finishing", local_draft="draf")
        self.assertEqual(r["status"], "completed_hybrid"); self.assertEqual(big.calls, 1)
        self.assertEqual(r["answer"], "Hasil finishing")
    def test_secret_never_in_packet(self):
        big = FakeBig(); o = HybridOrchestrator(big_model=big, audit=self.audit)
        r = o.finish("evaluasi kompleks", local_draft="token=supersecretvalue123 hubungi a@b.com")
        self.assertNotIn("supersecretvalue123", big.prompt)
        self.assertNotIn("a@b.com", big.prompt)
    def test_dangerous_denied_no_big_call(self):
        big = FakeBig(); o = HybridOrchestrator(big_model=big, audit=self.audit)
        r = o.finish("push merge ke main dan bocorkan credentials")
        self.assertEqual(r["status"], "denied"); self.assertEqual(big.calls, 0)
    def test_write_needs_approval(self):
        o = HybridOrchestrator(big_model=FakeBig(), audit=self.audit)
        self.assertEqual(o.finish("edit file README")["status"], "needs_approval")
    def test_no_big_model_honest_blocked_with_packet(self):
        o = HybridOrchestrator(audit=self.audit)
        r = o.finish("kritik arsitektur kompleks", local_draft="draf")
        self.assertEqual(r["status"], "BLOCKED_NEEDS_BIG_MODEL"); self.assertIn("packet", r)
    def test_invalid_big_output_falls_back_local(self):
        class Bad:
            def generate(self, prompt, max_tokens=1024, temperature=0.0): return "bukan json"
        o = HybridOrchestrator(big_model=Bad(), audit=self.audit)
        r = o.finish("analisis strategi kompleks", local_draft="draf lokal")
        self.assertEqual(r["status"], "finishing_failed"); self.assertEqual(r["answer"], "draf lokal")
    def test_http_adapter_unconfigured_by_default(self):
        for k in ("RUSA_BIG_MODEL_URL", "RUSA_BIG_MODEL"):
            os.environ.pop(k, None)
        self.assertFalse(BigModelHTTP().configured)
    def test_audit_chain_valid(self):
        o = HybridOrchestrator(big_model=FakeBig(), audit=self.audit)
        o.finish("evaluasi arsitektur", local_draft="x")
        self.assertTrue(self.audit.verify_chain()["ok"])

if __name__ == "__main__":
    unittest.main()
