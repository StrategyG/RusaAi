# RusaAi MVP 0.1: AuditLog hash-chain append-only (JSONL).
# Setiap gate decision + hasil tool terekam dengan timestamp dan
# hash berantai (prev_hash -> hash) agar perubahan tersembunyi terdeteksi.
import hashlib, json, os, time
from .config import PROJECT_ROOT

def _canon(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)

class AuditLog:
    def __init__(self, path=None):
        self.path = path or os.path.join(PROJECT_ROOT, "audit", "audit.jsonl")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)

    def _last_hash(self):
        if not os.path.exists(self.path):
            return "0" * 64
        last = ""
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    last = line
        if not last:
            return "0" * 64
        try:
            return json.loads(last).get("hash", "0" * 64)
        except Exception:
            return "0" * 64

    def record(self, event, tool=None, decision=None, rule_id=None, args=None, result=None):
        entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "event": event, "tool": tool, "decision": decision, "rule_id": rule_id, "args_digest": hashlib.sha256(_canon(args or {}).encode()).hexdigest()[:16], "result_digest": hashlib.sha256(_canon(result or {}).encode()).hexdigest()[:16], "prev_hash": self._last_hash()}
        entry["hash"] = hashlib.sha256(_canon(entry).encode()).hexdigest()
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(_canon(entry) + "\n")
        return entry

    def verify_chain(self):
        if not os.path.exists(self.path):
            return {"ok": True, "entries": 0, "broken_seq": None}
        prev = "0" * 64
        n = 0
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                n += 1
                e = json.loads(line)
                if e.get("prev_hash") != prev:
                    return {"ok": False, "entries": n, "broken_seq": n}
                body = {k: v for k, v in e.items() if k != "hash"}
                if hashlib.sha256(_canon(body).encode()).hexdigest() != e.get("hash"):
                    return {"ok": False, "entries": n, "broken_seq": n}
                prev = e["hash"]
        return {"ok": True, "entries": n, "broken_seq": None}

    def summary(self):
        v = self.verify_chain()
        return {"path": self.path, "entries": v["entries"], "chain_ok": v["ok"], "broken_seq": v["broken_seq"]}
