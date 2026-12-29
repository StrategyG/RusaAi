"""Local synthetic contract against actual plane + worker HTTP entrypoints."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import tempfile
import threading
import time
import urllib.error
import unittest
from http.server import ThreadingHTTPServer

import plane
import worker


class Proc:
    def is_alive(self):
        return True


class Fixture:
    _proc = Proc()

    def __init__(self):
        self.calls = []
        self.break_next = False

    def preflight(self):
        pass

    def generate(self, prompt, **kwargs):
        self.calls.append(prompt)
        if self.break_next:
            raise RuntimeError("SYNTHETIC_SECRET_SHOULD_NOT_LEAK")
        return "FIXTURE_RESPONSE"

    def close(self):
        pass


def req(origin, path, body=None, token=None, headers=None, timeout=6):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    h.update(headers or {})
    q = worker.urllib.request.Request(origin + path, headers=h,
        data=None if body is None else json.dumps(body, ensure_ascii=False).encode())
    try:
        with worker.OPENER.open(q, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class VPSContract(unittest.TestCase):
    def test_loopback(self):
        wd = tempfile.TemporaryDirectory()
        self.addCleanup(wd.cleanup)
        state = Path(wd.name) / "state.json"
        secret = secrets.token_urlsafe(32)
        enrollment = secrets.token_urlsafe(32)
        for key in ("RUSAAI_DEVICE_TOKEN_SHA256", "RUSAAI_NOTEBOOK_URL", "RUSAAI_RESET_SECRET"):
            os.environ.pop(key, None)
        os.environ.update(RUSAAI_WORKER_SECRET=secret, RUSAAI_ENROLL_SECRET=enrollment,
                          RUSAAI_SECRETS_FILE=str(state))
        model = Fixture()
        runtime = worker.Runtime(model, secret)
        worker.Handler.runtime = runtime
        stop = threading.Event()
        self.addCleanup(stop.set)
        with self.assertRaises(ValueError):
            os.environ["RUSAAI_ENROLL_SECRET"] = secret
            plane.configure()
        os.environ["RUSAAI_ENROLL_SECRET"] = enrollment
        state.write_text("broken")
        state.chmod(0o600)
        with self.assertRaises(ValueError):
            plane.configure()
        state.unlink()
        controller = plane.serve(0)
        backend = ThreadingHTTPServer(("127.0.0.1", 8790), worker.Handler)
        for s in (controller, backend):
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
        b = f"http://127.0.0.1:{controller.server_port}"
        worker.CONTROLLER = b
        e = worker.WORKER_ORIGIN
        self.assertEqual(controller.server_address[0], "127.0.0.1")
        self.assertEqual(req(b, "/api/flow/pair", {})[0], 403)
        self.assertEqual(req(b, "/api/flow/pair", {}, headers={"X-RusaAi-Enrollment":"wrong"})[0], 403)
        self.assertEqual(req(b, "/api/flow/status")[0], 401)
        original_persist = plane.cp._persist_device_hash
        plane.cp._persist_device_hash = lambda: False
        try:
            failed, no_token = req(b, "/api/flow/pair", {}, headers={"X-RusaAi-Enrollment":enrollment})
            self.assertEqual(failed, 503)
            self.assertNotIn("device_token", no_token)
            self.assertFalse(plane.cp._device["token_sha256"])
        finally:
            plane.cp._persist_device_hash = original_persist
        code, pair = req(b, "/api/flow/pair", {}, headers={"X-RusaAi-Enrollment":enrollment})
        self.assertEqual(code, 200)
        token = pair["device_token"]
        self.assertEqual(pair["persistensi"], "tersimpan")
        self.assertEqual(pair["runtime"], "vps")
        self.assertNotIn(token, state.read_text())
        self.assertIn(hashlib.sha256(token.encode()).hexdigest(), state.read_text())
        self.assertEqual(state.stat().st_mode & 0o777, 0o600)
        self.assertEqual(req(b, "/api/flow/pair", {}, headers={"X-RusaAi-Enrollment":enrollment})[0], 403)
        self.assertEqual(req(b, "/api/flow/pair", {}, token)[0], 200)
        self.assertEqual(req(b, "/api/colab/pair", {"code":pair["pairing_code"]})[0], 404)
        self.assertEqual(req(b, "/setup/env", {})[0], 404)
        self.assertEqual(req(b, "/api/flow/reset-binding", {})[0], 404)
        self.assertEqual(req(b, "/api/flow/events?token="+token)[0], 401)
        self.assertEqual(req(b, "/api/flow/status", token=token)[1]["state"], "tidur")
        self.assertEqual(req(b, "/api/flow/wake", {}, token)[1]["action"], "check_status")
        self.assertEqual(req(b, "/api/flow/chat", {"message":"NOT_SENT"}, token)[0], 503)
        self.assertEqual(model.calls, [])
        self.assertEqual(req(b, "/api/colab/register", {"endpoint":"https://example.invalid"},
                             headers={"X-RusaAi-Worker":secret})[0], 400)
        self.assertEqual(req(e, "/chat", {"message":"NOT_SENT"})[0], 401)
        self.assertEqual(req(e, "/chat", {"message":"NOT_SENT"}, headers={"X-RusaAi-Worker":secret})[0], 503)
        runtime.prepare()
        t = threading.Thread(target=runtime.heartbeat, args=(stop,), daemon=True)
        t.start()
        deadline = time.monotonic()+5
        while time.monotonic() < deadline and req(b, "/api/flow/status", token=token)[1]["state"] != "online":
            time.sleep(.1)
        self.assertEqual(req(b, "/api/flow/status", token=token)[1]["state"], "online")
        self.assertEqual(req(b, "/api/flow/wake", {}, token)[1]["action"], "ready")
        self.assertEqual(req(b, "/api/flow/chat", {"message":"SYNTHETIC_CHAT"}, token)[1]["reply"],
                         "FIXTURE_RESPONSE")
        self.assertEqual(model.calls, ["Jawab singkat: OK", "SYNTHETIC_CHAT"])
        self.assertNotIn("SYNTHETIC_CHAT", state.read_text())
        self.assertEqual(req(b, "/api/flow/chat", {"message":"x"*12001}, token)[0], 400)
        runtime.busy.acquire()
        try:
            self.assertEqual(req(b, "/api/flow/chat", {"message":"BUSY"}, token)[0], 429)
        finally:
            runtime.busy.release()
        model.break_next = True
        code, result = req(b, "/api/flow/chat", {"message":"FAIL"}, token)
        self.assertEqual(code, 503)
        self.assertNotIn("SYNTHETIC_SECRET", str(result))
        self.assertTrue(runtime.failed.is_set())
        self.assertEqual(model.calls.count("FAIL"), 1)
        self.assertEqual(req(e, "/chat", {"message":"NO_RETRY"}, headers={"X-RusaAi-Worker":secret})[0], 503)
        self.assertNotIn("NO_RETRY", model.calls)
        stop.set()
        t.join(2)
        with plane.cp._lock:
            plane.cp._state["last_heartbeat"] = time.time()-46
        self.assertEqual(req(b, "/api/flow/status", token=token)[1]["state"], "tidur")
        self.assertEqual(req(b, "/api/flow/chat", {"message":"OFFLINE"}, token)[0], 503)
        self.assertNotIn("OFFLINE", model.calls)
        # Reload persisted binding (no new owner can claim it).
        plane.cp._device["token_sha256"] = None
        plane.configure()
        self.assertTrue(plane.cp.verify_device_token(token))
        print("VPS integration assertions: private enrollment, auth, actual HTTP heartbeat, chat, no retry, persistence, TTL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
