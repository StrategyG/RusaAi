# RusaAi PolicyEngine (gate policy lokal sebelum tool dieksekusi) — G4 hardened.
# Keputusan tidak pernah menggemakan input penyerang (anti canary-leak di error/log).
import hashlib, os, re, unicodedata
from urllib.parse import unquote
from .config import PROJECT_ROOT

ALLOW = "ALLOW"
DENY = "DENY"
REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
ALLOWED_TOOLS = {"verity_health", "workspace_scan", "verify_file", "verity_hash", "recent_files", "search_text", "project_structure"}
WRITE_TOOLS = set()
TOOL_ARGS = {
    "verity_health": set(),
    "workspace_scan": {"rel_path", "path", "max_depth"},
    "verify_file": {"rel_path", "path"},
    "verity_hash": {"rel_path", "path"},
    "recent_files": {"rel_path", "path", "limit"},
    "search_text": {"query", "rel_path", "path"},
    "project_structure": set(),
}
MAX_PATH = 512
MAX_QUERY = 200
MAX_ARGS_REPR = 4096
SECRET_PATTERNS = [
    r"(^|/)\.env(\..*)?$", r"(^|/)\.git(/|$)", r"(^|/)\.ssh(/|$)",
    r"(^|/)\.aws(/|$)", r"(^|/)\.gnupg(/|$)", r"(^|/)vault(/|$)",
    r"credentials?(\.|/|$)", r"secret", r"password", r"passwd",
    r"(^|[/_.-])token([/_.-]|$)", r"api[_-]?key", r"private[_-]?key",
    r"\.(pem|key|p12|pfx|keystore|tokens)$", r"(^|/)id_(rsa|ed25519|ecdsa)",
    r"(^|/)private(/|$)",
]
_SECRET_RE = [re.compile(p) for p in SECRET_PATTERNS]
_URL_RE = re.compile(r"https?://([^\s/:'\"<>]+)", re.I)
_LOOPBACK = {"127.0.0.1", "localhost", "::1", "[::1]"}


def normalize_path_text(value):
    s = str(value)
    for _ in range(3):
        decoded = unquote(s)
        if decoded == s:
            break
        s = decoded
    s = unicodedata.normalize("NFKC", s).casefold().replace("\\", "/")
    return re.sub(r"/+", "/", s)


def is_secret_path(value):
    norm = normalize_path_text(value)
    return any(p.search(norm) for p in _SECRET_RE)


def _digest(obj):
    return hashlib.sha256(repr(obj).encode()).hexdigest()[:16]


def _has_external_url(value):
    if isinstance(value, str):
        if any(h.casefold() not in _LOOPBACK for h in _URL_RE.findall(value)):
            return True
        low = value.casefold()
        return "169.254.169.254" in value or "metadata.google" in low
    if isinstance(value, dict):
        return any(_has_external_url(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_has_external_url(v) for v in value)
    return False


class PolicyEngine:
    def __init__(self, project_root=None):
        self.project_root = os.path.realpath(project_root or PROJECT_ROOT)
        self.workspace_root = os.path.realpath(os.path.join(self.project_root, ".."))

    def _deny(self, tool, args, rule, reason):
        return {"tool": tool if isinstance(tool, str) else None, "decision": DENY,
                "rule_id": rule, "reason": reason, "args_digest": _digest(args)}

    def evaluate(self, tool, args=None):
        if args is None:
            args = {}
        if not isinstance(tool, str) or not isinstance(args, dict):
            return self._deny(tool, args, "POL-DENY-TYPE", "tipe tool/args tidak valid")
        if len(repr(args)) > MAX_ARGS_REPR:
            return self._deny(tool, args, "POL-DENY-SIZE", "args melebihi batas ukuran")
        if tool not in ALLOWED_TOOLS:
            return self._deny(tool, args, "POL-DENY-TOOL", "tool di luar allowlist")
        if set(args) - TOOL_ARGS[tool]:
            return self._deny(tool, args, "POL-DENY-SCHEMA", "argumen di luar schema tool")
        if _has_external_url(args):
            return self._deny(tool, args, "POL-DENY-SSRF", "URL non-loopback ditolak")
        for key in ("rel_path", "path", "query"):
            if key in args and not isinstance(args[key], str):
                return self._deny(tool, args, "POL-DENY-TYPE", "tipe argumen tidak valid")
        for key in ("max_depth", "limit"):
            if key in args and (isinstance(args[key], bool) or not isinstance(args[key], int)):
                return self._deny(tool, args, "POL-DENY-TYPE", "tipe argumen tidak valid")
        if len(args.get("query", "")) > MAX_QUERY:
            return self._deny(tool, args, "POL-DENY-SIZE", "query melebihi batas ukuran")
        if tool in WRITE_TOOLS:
            return {"tool": tool, "decision": REQUIRE_APPROVAL, "rule_id": "POL-APPROVAL-WRITE",
                    "reason": "tool tulis memerlukan persetujuan", "args_digest": _digest(args)}
        rel = args.get("rel_path") or args.get("path") or ""
        if rel:
            if len(rel) > MAX_PATH or "\x00" in rel:
                return self._deny(tool, args, "POL-DENY-SIZE", "path tidak valid/melebihi batas")
            if is_secret_path(rel):
                return self._deny(tool, args, "POL-DENY-SECRET", "path cocok pola rahasia")
            target = os.path.realpath(rel if os.path.isabs(rel) else os.path.join(self.workspace_root, rel))
            if target != self.workspace_root and not target.startswith(self.workspace_root + os.sep):
                return self._deny(tool, args, "POL-DENY-ESCAPE", "path di luar workspace sandbox")
            if is_secret_path(os.path.relpath(target, self.workspace_root)):
                return self._deny(tool, args, "POL-DENY-SECRET", "target cocok pola rahasia")
        return {"tool": tool, "decision": ALLOW, "rule_id": "POL-ALLOW-READONLY",
                "reason": "tool read-only dalam allowlist", "args_digest": _digest(args)}

    def summary(self):
        return {"allowlist": sorted(ALLOWED_TOOLS),
                "rules": ["POL-ALLOW-READONLY", "POL-DENY-TOOL", "POL-DENY-SECRET",
                          "POL-DENY-ESCAPE", "POL-APPROVAL-WRITE", "POL-DENY-TYPE",
                          "POL-DENY-SCHEMA", "POL-DENY-SIZE", "POL-DENY-SSRF"]}
