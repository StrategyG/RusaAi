# RusaAi MVP 0.1: PolicyEngine (gate policy lokal sebelum tool dieksekusi).
# Pola: gate decisions terekam audit dengan timestamp (auditability).
import hashlib, os, re
from .config import PROJECT_ROOT

ALLOW = "ALLOW"
DENY = "DENY"
REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
ALLOWED_TOOLS = {"verity_health", "workspace_scan", "verify_file", "verity_hash", "recent_files", "search_text", "project_structure"}
SECRET_PATTERNS = [r"(^|/)\.env(\..*)?$", r"credentials\.json", r"\.token$", r"\.pem$", r"\.key$", r"/root/vault/", r"(^|/)\.git(/|$)"]
WRITE_TOOLS = set()

def _digest(obj):
    return hashlib.sha256(repr(obj).encode()).hexdigest()[:16]

class PolicyEngine:
    def __init__(self, project_root=None):
        self.project_root = os.path.realpath(project_root or PROJECT_ROOT)
        self.workspace_root = os.path.realpath(os.path.join(self.project_root, ".."))

    def evaluate(self, tool, args=None):
        args = args or {}
        d = {"tool": tool, "decision": ALLOW, "rule_id": "POL-ALLOW-READONLY", "reason": "tool read-only dalam allowlist", "args_digest": _digest(args)}
        if tool not in ALLOWED_TOOLS:
            d.update(decision=DENY, rule_id="POL-DENY-TOOL", reason=f"tool di luar allowlist MVP 0.1: {tool}")
            return d
        rel = str(args.get("rel_path") or args.get("path") or "")
        if rel:
            for pat in SECRET_PATTERNS:
                if re.search(pat, rel):
                    d.update(decision=DENY, rule_id="POL-DENY-SECRET", reason=f"path cocok pola rahasia: {pat}")
                    return d
            target = os.path.realpath(rel if os.path.isabs(rel) else os.path.join(self.workspace_root, rel))
            if target != self.workspace_root and not target.startswith(self.workspace_root + os.sep):
                d.update(decision=DENY, rule_id="POL-DENY-ESCAPE", reason="path di luar workspace sandbox")
                return d
            if tool in WRITE_TOOLS:
                d.update(decision=REQUIRE_APPROVAL, rule_id="POL-APPROVAL-WRITE", reason="tool tulis memerlukan persetujuan")
        return d

    def summary(self):
        return {"allowlist": sorted(ALLOWED_TOOLS), "rules": ["POL-ALLOW-READONLY", "POL-DENY-TOOL", "POL-DENY-SECRET", "POL-DENY-ESCAPE", "POL-APPROVAL-WRITE"]}
