"""Tes wiring chat->GGUF memakai FAKE model berlabel tes.
Bukan bukti model nyata/pasar; model nyata terbukti terpisah di Colab."""
import os, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock
from webapp import features

class FakeModel:
    def __init__(self, path): self.path = path
    def generate(self, prompt, max_tokens=256, temperature=0.1):
        return "Jawaban fake model tes."

class GagalModel:
    def __init__(self, path): pass
    def generate(self, prompt, max_tokens=256, temperature=0.1):
        raise RuntimeError("gagal tes")

class WiringChatGgufTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.model = Path(self.tmp.name) / "m.gguf"; self.model.write_bytes(b"GGUFtes")
        self.env = mock.patch.dict(os.environ, {"RUSA_MODEL_PATH": str(self.model)})
        self.env.start()
        fake = types.ModuleType("llama_cpp")
        import importlib.machinery
        fake.__spec__ = importlib.machinery.ModuleSpec("llama_cpp", None)
        self.mod = mock.patch.dict(sys.modules, {"llama_cpp": fake}); self.mod.start()
        features._MODEL_SINGLETON.update(instance=None, path=None)
    def tearDown(self):
        features.model_factory = None
        features._MODEL_SINGLETON.update(instance=None, path=None)
        self.mod.stop(); self.env.stop(); self.tmp.cleanup()
    def test_model_tersedia_dipakai_dan_berlabel(self):
        features.model_factory = FakeModel
        ans, src = features.generate_chat_answer("halo", "fallback demo")
        self.assertEqual(src, "model_gguf_lokal"); self.assertIn("fake model", ans)
    def test_model_gagal_fallback_jujur(self):
        features.model_factory = GagalModel
        ans, src = features.generate_chat_answer("halo", "fallback demo")
        self.assertEqual(src, "demo_deterministik_gagal_model"); self.assertIn("fallback demo", ans)
    def test_satu_inferensi_sibuk_fallback(self):
        features.model_factory = FakeModel
        self.assertTrue(features._INFERENCE_LOCK.acquire(blocking=False))
        try:
            ans, src = features.generate_chat_answer("halo", "fallback demo")
        finally:
            features._INFERENCE_LOCK.release()
        self.assertEqual(src, "demo_deterministik_sibuk")
    def test_tanpa_file_demo(self):
        os.environ["RUSA_MODEL_PATH"] = str(Path(self.tmp.name) / "tidak-ada.gguf")
        with mock.patch.object(features, "_model_candidates",
                               return_value=[Path(self.tmp.name) / "tidak-ada.gguf"]):
            ans, src = features.generate_chat_answer("halo", "fallback demo")
        self.assertEqual((ans, src), ("fallback demo", "demo_deterministik"))

if __name__ == "__main__":
    unittest.main()
