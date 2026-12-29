"""Opt-in real CPU inference; uses only non-sensitive synthetic prompts/loopback."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time

from test_vps import req

HERE = Path(__file__).resolve().parent
CP = "http://127.0.0.1:8787"


def wait_for(fn, seconds=180):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            result = fn()
            if result:
                return result
        except OSError:
            pass
        time.sleep(.5)
    raise RuntimeError("condition timed out")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: smoke_real.py /absolute/model.gguf SHA256")
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("RUSAAI_", "RUSA_")):
            del env[key]
    with tempfile.TemporaryDirectory() as wd:
        state = Path(wd) / "state.json"
        env.update(RUSA_MODEL_PATH=str(Path(sys.argv[1]).resolve()), RUSA_MODEL_SHA256=sys.argv[2],
                   RUSAAI_WORKER_SECRET=secrets.token_urlsafe(32),
                   RUSAAI_ENROLL_SECRET=secrets.token_urlsafe(32), RUSAAI_SECRETS_FILE=str(state))
        children = []
        def start(name):
            proc = subprocess.Popen([sys.executable, str(HERE / name)], env=env)
            children.append(proc)
            return proc
        try:
            start("plane.py")
            wait_for(lambda: req(CP, "/health")[0] == 200, 10)
            status, pair = req(CP, "/api/flow/pair", {}, headers={
                "X-RusaAi-Enrollment":env["RUSAAI_ENROLL_SECRET"]})
            assert status == 200
            token = pair["device_token"]
            assert req(CP, "/api/flow/status", token=token)[1]["state"] == "tidur"
            print("PASS 1: private enrollment and sleeping status", flush=True)
            first = start("worker.py")
            wait_for(lambda: req(CP, "/api/flow/status", token=token)[1]["state"] == "online" if children[-1].poll() is None else (_ for _ in ()).throw(RuntimeError("worker exited before ready")))
            print("PASS 2: real model loaded, startup inference, authenticated heartbeat", flush=True)
            t = time.monotonic()
            status, response = req(CP, "/api/flow/chat", {"message":"Jawab angka saja: 2 + 3 = ?"}, token, timeout=100)
            assert status == 200 and "5" in response["reply"]
            print(f"PASS 3: actual Qwen response in {time.monotonic()-t:.2f}s: {response['reply']!r}", flush=True)
            assert hashlib.sha256(token.encode()).hexdigest() in state.read_text()
            assert "2 + 3" not in state.read_text() and token not in state.read_text()
            print("PASS 4: no prompt or raw device token in persisted state", flush=True)
            first.terminate(); first.wait(15)
            wait_for(lambda: req(CP, "/api/flow/status", token=token)[1]["state"] == "tidur", 55)
            assert req(CP, "/api/flow/chat", {"message":"test offline"}, token)[0] == 503
            print("PASS 5: worker termination, TTL, offline 503", flush=True)
            start("worker.py")
            wait_for(lambda: req(CP, "/api/flow/status", token=token)[1]["state"] == "online" if children[-1].poll() is None else (_ for _ in ()).throw(RuntimeError("worker exited before ready")))
            status, response = req(CP, "/api/flow/chat", {"message":"Jawab satu kata bahasa Indonesia: halo"}, token, timeout=100)
            assert status == 200 and response["reply"].strip()
            print(f"PASS 6: restart (no re-enrollment), response: {response['reply']!r}", flush=True)
            print("REAL VPS CPU SMOKE 6/6 PASS; local processes, not Google Cloud deployment", flush=True)
        finally:
            for proc in children[::-1]:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(10)
                    except subprocess.TimeoutExpired:
                        proc.kill(); proc.wait()


if __name__ == "__main__":
    main()
