"""Append-only JSONL hash chain with pre-append integrity verification.

Tamper-evident, not tamper-proof: an attacker able to rewrite the whole file can
recompute hashes. Anchor exported chain heads externally for stronger assurance.
"""
import hashlib, json, os, threading, time
try:
    import fcntl
except ImportError:  # Windows: tanpa fcntl, kunci thread proses ini
    fcntl = None
_THREAD_LOCK = threading.Lock()
from .config import PROJECT_ROOT

def _canon(obj): return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),default=str)

class AuditIntegrityError(RuntimeError): pass

class AuditLog:
    def __init__(self,path=None):
        self.path=path or os.path.join(PROJECT_ROOT,'audit','audit.jsonl')
        os.makedirs(os.path.dirname(os.path.abspath(self.path)),exist_ok=True)

    def verify_chain(self):
        prev='0'*64; n=0
        if not os.path.exists(self.path): return {'ok':True,'entries':0,'broken_seq':None,'head':prev}
        with open(self.path,encoding='utf-8') as f:
            for line in f:
                if not line.strip(): continue
                n+=1
                try: entry=json.loads(line)
                except json.JSONDecodeError: return {'ok':False,'entries':n,'broken_seq':n,'head':prev}
                digest=entry.get('hash'); body={k:v for k,v in entry.items() if k!='hash'}
                if entry.get('prev_hash')!=prev or hashlib.sha256(_canon(body).encode()).hexdigest()!=digest:
                    return {'ok':False,'entries':n,'broken_seq':n,'head':prev}
                prev=digest
        return {'ok':True,'entries':n,'broken_seq':None,'head':prev}

    def record(self,event,tool=None,decision=None,rule_id=None,args=None,result=None):
        # Exclusive file lock makes concurrent writers serialize verification + append.
        with _THREAD_LOCK, open(self.path,'a+',encoding='utf-8') as f:
            if fcntl is not None:
                fcntl.flock(f.fileno(),fcntl.LOCK_EX)
            f.seek(0); prev='0'*64; n=0
            for line in f:
                if not line.strip(): continue
                n+=1
                try: e=json.loads(line)
                except json.JSONDecodeError as exc: raise AuditIntegrityError(f'Audit JSON rusak pada baris {n}.') from exc
                body={k:v for k,v in e.items() if k!='hash'}
                if e.get('prev_hash')!=prev or hashlib.sha256(_canon(body).encode()).hexdigest()!=e.get('hash'):
                    raise AuditIntegrityError(f'Hash-chain rusak pada baris {n}; append ditolak.')
                prev=e['hash']
            entry={'ts':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'event':event,'tool':tool,'decision':decision,'rule_id':rule_id,
                   'args_digest':hashlib.sha256(_canon(args or {}).encode()).hexdigest(),
                   'result_digest':hashlib.sha256(_canon(result or {}).encode()).hexdigest(),'prev_hash':prev}
            entry['hash']=hashlib.sha256(_canon(entry).encode()).hexdigest()
            f.seek(0,os.SEEK_END); f.write(_canon(entry)+'\n'); f.flush(); os.fsync(f.fileno())
            if fcntl is not None:
                fcntl.flock(f.fileno(),fcntl.LOCK_UN)
        return entry

    def summary(self):
        v=self.verify_chain(); return {'path':self.path,'entries':v['entries'],'chain_ok':v['ok'],'broken_seq':v['broken_seq'],'head':v['head']}
