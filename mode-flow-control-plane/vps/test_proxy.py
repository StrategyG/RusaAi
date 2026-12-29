"""Actual Caddy local proxy routing; TLS config validation is separate."""
import http.client
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import unittest

from test_vps import req

HERE = Path(__file__).resolve().parent


class Proxy(unittest.TestCase):
    def test_private_gate(self):
        with tempfile.TemporaryDirectory() as wd:
            env = os.environ.copy()
            for k in list(env):
                if k.startswith(("RUSAAI_", "RUSA_")):
                    del env[k]
            enroll = secrets.token_urlsafe(32)
            env.update(RUSAAI_WORKER_SECRET=secrets.token_urlsafe(32),
                       RUSAAI_ENROLL_SECRET=enroll,
                       RUSAAI_SECRETS_FILE=str(Path(wd)/"state.json"),
                       RUSAAI_DOMAIN="http://127.0.0.1:8890",
                       RUSAAI_ENROLL_VPN_IP="127.0.0.2",
                       XDG_DATA_HOME=wd, XDG_CONFIG_HOME=wd)
            with open(Path(wd)/"caddy.log","w") as log:
                plane = subprocess.Popen([sys.executable, str(HERE/"plane.py")], env=env,
                                         stdout=log, stderr=log)
                proxy = subprocess.Popen([os.environ["CADDY_BIN"], "run", "--config",
                                         str(HERE/"Caddyfile"), "--adapter", "caddyfile"],
                                         env=env, stdout=log, stderr=log)
                try:
                    end = time.monotonic()+10
                    while time.monotonic() < end:
                        try:
                            if req("http://127.0.0.1:8890","/health")[0]==200:
                                break
                        except OSError:
                            time.sleep(.2)
                    else:
                        self.fail("proxy not ready")
                    def request(src,path,headers=None):
                        conn=http.client.HTTPConnection("127.0.0.1",8890,timeout=5,
                                                       source_address=(src,0))
                        try:
                            conn.request("POST",path,"{}",headers or {})
                            response=conn.getresponse()
                            raw=response.read()
                            return response.status, raw
                        finally:
                            conn.close()
                    evil={"X-RusaAi-Enrollment":enroll,"X-Forwarded-For":"127.0.0.2"}
                    self.assertEqual(request("127.0.0.1","/api/flow/pair",evil)[0],403)
                    self.assertEqual(request("127.0.0.1","/api/colab/register")[0],404)
                    self.assertEqual(request("127.0.0.1","/setup/env")[0],404)
                    code, body=request("127.0.0.2","/api/flow/pair")
                    self.assertEqual(code,200)
                    token=json.loads(body)["device_token"]
                    self.assertEqual(request("127.0.0.2","/api/flow/pair")[0],403)
                    self.assertEqual(request("127.0.0.1","/api/flow/pair",
                                            {"Authorization":"Bearer "+token})[0],200)
                    print("CADDY PROXY PASS: six assertions (loopback peer simulation, not live VPN/TLS)")
                finally:
                    for p in (proxy,plane):
                        p.terminate()
                        p.wait(10)


if __name__=="__main__":
    unittest.main(verbosity=2)
