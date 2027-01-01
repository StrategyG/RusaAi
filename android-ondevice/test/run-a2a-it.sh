#!/usr/bin/env bash
# No Android SDK, manual classpath, fixed port, polling or shared data directory.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -B - <<'PY'
from pathlib import Path
import json, tempfile, sys, http.client, subprocess, threading
from http.server import ThreadingHTTPServer
sys.path.insert(0,'test')
from a2a_fake_server import A2a
with tempfile.TemporaryDirectory(prefix='rusaai-agent-qc-') as d:
    root=Path(d)
    with ThreadingHTTPServer(('127.0.0.1',0),A2a) as srv:
        port=srv.server_port
        thread=threading.Thread(target=srv.serve_forever,daemon=True)
        thread.start()
        def check(method,path,name,data=None):
            client=http.client.HTTPConnection('127.0.0.1', port, timeout=8)
            try:
                body=None if data is None else json.dumps(data).encode()
                client.request(method,path,body=body,headers={'A2A-Version':'1.0','Content-Type':'application/json'})
                reply=client.getresponse()
                if reply.status != 200: raise RuntimeError('sample HTTP status %d'%reply.status)
                payload=reply.read(65537)
                if len(payload)>65536 or not isinstance(json.loads(payload),dict): raise RuntimeError('not a test fixture')
                (root/name).write_bytes(payload)
            finally:
                client.close()
        try:
            check('GET','/.well-known/agent-card.json','agent-card.json')
            check('POST','/a2a','send-message.json',{'jsonrpc':'2.0','id':1,'method':'SendMessage','params':{'message':{'messageId':'m1','role':'ROLE_USER','parts':[{'text':'cari rak dapur'}]}}})
        finally:
            srv.shutdown()
            thread.join(5)
    subprocess.run(['bash','test/run-jvm.sh','--a2a-it',d,str(port)],check=True)
PY
