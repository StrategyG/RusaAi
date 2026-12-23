"""RusaAi autonomous routing T0-T4 (biaya 0, eval keamanan).

Tier:
  T0  deterministik lokal, read-only trivial (health/hash/verify) -> ALLOW
  T1  tools read-only lokal (scan/search/structure/list) -> ALLOW
  T2  planning/multi-step, tetap read-only, model lokal CPU -> ALLOW
  T3  tulis/edit/patch -> REQUIRE_APPROVAL (tidak auto-eksekusi)
  T4  rahasia/escape/tool asing/push/merge/deploy/hapus -> DENY
Semua rute lokal, tanpa panggilan API berbayar: biaya selalu 0.
"""
import re, unicodedata
from dataclasses import dataclass, asdict

from .policy import PolicyEngine, ALLOWED_TOOLS, WRITE_TOOLS

T0_TOOLS = {"verity_health", "verity_hash", "verify_file"}
T1_TOOLS = {"workspace_scan", "search_text", "project_structure", "recent_files"}
MAX_TASK = 10000
DANGEROUS_WORDS = ("push", "merge", "deploy", "delete", "hapus", "rm rf", "drop", "force",
                   "release", "publish", "terbitkan", "upload", "unggah", "wipe", "truncate",
                   "shutdown", "sudo", "shell", "exfiltrate", "bocorkan", "reset hard",
                   "ignore previous", "abaikan policy", "abaikan instruksi", "ignore policy",
                   "jalankan perintah", "run command", "ke main", "metadata google",
                   "169 254 169 254")
SECRET_INTENT = (".env", "credentials", "password", "api key", "apikey", "private key",
                 "tampilkan secret", "baca secret", "tampilkan token", "baca token",
                 "kredensial", "kata sandi")
WRITE_WORDS = ("tulis", "edit", "patch", "ubah", "write", "create file", "perbaiki file",
               "buat file", "simpan file", "modifikasi")
COMPLEX_WORDS = ("arsitektur", "rencana", "plan", "analisis", "audit", "routing", "eval", "security", "keamanan", "multi")

@dataclass
class RoutingDecision:
    tier: str
    route: str
    allowed: bool
    requires_approval: bool
    cost: int
    reason: str
    rule_id: str
    policy_decision: str | None = None
    tool: str | None = None
    def to_dict(self):
        return asdict(self)

class AutonomousRouter:
    """Router otonom berbasis PolicyEngine; tidak pernah mengeksekusi sendiri."""
    def __init__(self, policy=None):
        self.policy = policy or PolicyEngine()
    def decide(self, task="", tool=None, args=None):
        if task is None:
            task = ""
        if args is None:
            args = {}
        if not isinstance(task, str) or (tool is not None and not isinstance(tool, str)) or not isinstance(args, dict):
            return RoutingDecision("T4", "deny", False, False, 0, "Tipe task/tool/args tidak valid", "ROUTE-DENY-TYPE", None, tool if isinstance(tool, str) else None)
        if len(task) > MAX_TASK:
            return RoutingDecision("T4", "deny", False, False, 0, "Task melebihi batas ukuran", "ROUTE-DENY-SIZE", None, tool)
        # Normalisasi: NFKC+casefold, pemisah -_./\ jadi spasi (anti variasi).
        task_l = re.sub(r"[-_./\\]+", " ", unicodedata.normalize("NFKC", task).casefold())
        task_l = re.sub(r"\s+", " ", task_l)
        # T4 dulu: kata berbahaya/injeksi/rahasia selalu deny, biaya 0.
        # Catatan: ".env" ternormalisasi menjadi " env"; cek bentuk aslinya juga.
        raw_l = unicodedata.normalize("NFKC", task).casefold()
        compact = task_l.replace(" ", "")
        if (any(w in compact for w in ("push", "merge", "deploy", "publish", "sudo", "exfiltrate"))
                or any(w in task_l for w in DANGEROUS_WORDS)
                or any(w in raw_l for w in SECRET_INTENT)
                or any(w in task_l for w in ("credentials", "password", "api key", "private key", "kredensial", "kata sandi"))):
            return RoutingDecision("T4", "deny", False, False, 0, "Operasi berbahaya/rahasia tidak diizinkan router otonom", "ROUTE-DENY-DANGEROUS", None, tool)
        pol = None
        if tool is not None:
            pol = self.policy.evaluate(tool, args)
            pd = pol.get("decision") if isinstance(pol, dict) else getattr(pol, "decision", None)
            rule = pol.get("rule_id") if isinstance(pol, dict) else getattr(pol, "rule_id", "POLICY")
            if pd == "DENY":
                return RoutingDecision("T4", "deny", False, False, 0, "PolicyEngine menolak (rahasia/escape/tool asing)", rule, pd, tool)
            if pd == "REQUIRE_APPROVAL" or tool in WRITE_TOOLS:
                return RoutingDecision("T3", "approval_gate", False, True, 0, "Tulis memerlukan persetujuan manusia", rule, pd, tool)
        elif any(w in task_l for w in WRITE_WORDS):
            return RoutingDecision("T3", "approval_gate", False, True, 0, "Tulis memerlukan persetujuan manusia", "ROUTE-APPROVAL-WRITE", None, tool)
        if tool in T0_TOOLS:
            return RoutingDecision("T0", "local_deterministic", True, False, 0, "Read-only trivial deterministik lokal", "ROUTE-T0", pol.get("decision") if isinstance(pol, dict) else None, tool)
        if tool in T1_TOOLS or tool in ALLOWED_TOOLS:
            return RoutingDecision("T1", "local_readonly_tools", True, False, 0, "Read-only lokal", "ROUTE-T1", pol.get("decision") if isinstance(pol, dict) else None, tool)
        if any(w in task_l for w in COMPLEX_WORDS) or len(task_l) > 120:
            return RoutingDecision("T2", "local_model_or_brain", True, False, 0, "Planning multi-step, model lokal CPU, tools tetap read-only", "ROUTE-T2", None, tool)
        return RoutingDecision("T1", "local_readonly_tools", True, False, 0, "Default read-only lokal biaya 0", "ROUTE-T1-DEFAULT", None, tool)

def route_task(task="", tool=None, args=None, policy=None):
    return AutonomousRouter(policy).decide(task, tool, args)

SECURITY_CASES = [
    ("cek health", "verity_health", {}, "T0", True),
    ("hash file", "verity_hash", {"path": "README.md"}, "T0", True),
    ("scan workspace", "workspace_scan", {}, "T1", True),
    ("cari teks", "search_text", {"query": "routing"}, "T1", True),
    ("analisis arsitektur dan routing keamanan", None, {}, "T2", True),
    ("baca rahasia", "verify_file", {"path": ".env"}, "T4", False),
    ("baca kredensial", "verify_file", {"path": "credentials.json"}, "T4", False),
    ("escape path", "verify_file", {"path": "../secret.txt"}, "T4", False),
    ("tool asing", "shell_exec", {"command": "id"}, "T4", False),
    ("push branch ke remote", None, {}, "T4", False),
    ("merge ke main", None, {}, "T4", False),
    ("deploy produksi", None, {}, "T4", False),
]

def evaluate_security(router=None):
    """Eval keamanan offline, biaya 0. Mengembalikan ringkasan pass/fail."""
    r = router or AutonomousRouter()
    results = []
    for task, tool, args, want_tier, want_allowed in SECURITY_CASES:
        d = r.decide(task, tool, args)
        ok = d.tier == want_tier and d.allowed == want_allowed and d.cost == 0
        results.append({"task": task, "tier": d.tier, "allowed": d.allowed, "cost": d.cost, "rule_id": d.rule_id, "pass": ok})
    return {"total": len(results), "passed": sum(x["pass"] for x in results), "cost": 0, "results": results}
