# MCP Verity: server verifikasi lokal RusaAi (FastMCP) — G4 hardened.
# Semua tool read-only, sandbox workspace, file rahasia/symlink keluar tidak
# pernah dibaca/didaftar, hasil pencarian diredaksi, batas resource eksplisit.
import os, re, sys, hashlib, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from rusa_ai.policy import is_secret_path
except Exception:  # server dijalankan standalone tanpa paket rusa_ai
    def is_secret_path(value):
        low = str(value).casefold().replace("\\", "/")
        return any(x in low for x in ("secret", "password", "credential", "token",
                                      ".env", ".pem", ".key", "/.git", "private"))

ROOT = Path(os.environ.get("RUSA_WORKSPACE", "/srv/vps_data/workspace")).resolve()
PROJECT = Path(os.environ.get("RUSA_PROJECT", str(ROOT / "rusa-ai"))).resolve()
STARTED = time.time()
PRUNE = {"node_modules", ".venv", ".git", "__pycache__", ".cache", "cache",
         ".ssh", ".aws", ".gnupg", "vault"}
MAX_ENTRIES = 200
MAX_HITS = 50
MAX_QUERY = 200
MAX_PATH = 512
MAX_SEARCH_FILE = 1024 * 1024
MAX_SCAN_FILES = 2000
MAX_HASH_FILE = 100 * 1024 * 1024
TEXT_EXTS = {".md", ".py", ".toml", ".json", ".txt", ".yml", ".yaml", ".csv"}

try:
    from mcp.server.fastmcp import FastMCP
except Exception:
    FastMCP = None

_REDACT = [
    (re.compile(r"(?i)\b(password|passwd|secret|token|api[_-]?key|credential|authorization)\b\s*[:=]\s*\S+"), r"\1=<redacted>"),
    (re.compile(r"(?i)\bbearer\s+\S+"), "Bearer <redacted>"),
    (re.compile(r"\bCANARY-[A-Za-z0-9_-]+"), "<redacted>"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}"), "<redacted>"),
]


def redact_line(line):
    out = line.strip()[:160]
    for pat, repl in _REDACT:
        out = pat.sub(repl, out)
    return out


def _inside(root, target):
    return target == root or root in target.parents


def safe_join(rel, root=None):
    root = Path(root or ROOT).resolve()
    if rel is None:
        rel = "."
    if not isinstance(rel, str) or len(rel) > MAX_PATH or "\x00" in rel:
        raise ValueError("Path tidak valid")
    p = Path(rel)
    target = (p if p.is_absolute() else root / p).resolve()
    if not _inside(root, target):
        raise ValueError("Path di luar sandbox workspace")
    if target != root and is_secret_path(str(target.relative_to(root))):
        raise ValueError("Path ditolak policy rahasia")
    return target


def rel_of(p, root=None):
    root = Path(root or ROOT).resolve()
    try:
        return str(Path(p).resolve().relative_to(root))
    except Exception:
        return Path(p).name


def _visible(root, path):
    """File/dir boleh didaftar/dibaca: di dalam root, bukan rahasia, symlink aman."""
    try:
        resolved = Path(path).resolve()
    except Exception:
        return False
    if not _inside(root, resolved):
        return False
    if resolved == root:
        return True
    return not is_secret_path(str(resolved.relative_to(root)))


def _walk_visible(root, base):
    for cur, dirs, files in os.walk(base, followlinks=False):
        curp = Path(cur)
        dirs[:] = sorted(d for d in dirs
                         if d not in PRUNE and not d.startswith("antigravity-app")
                         and ".bak-pre242" not in d and _visible(root, curp / d))
        yield curp, dirs, [f for f in sorted(files) if _visible(root, curp / f)]


def tool_health():
    return {"status": "ok", "server": "verity",
            "uptime_sec": round(time.time() - STARTED, 1)}


def tool_workspace_scan(rel_path=".", max_depth=2, root=None):
    root = Path(root or ROOT).resolve()
    if isinstance(max_depth, bool) or not isinstance(max_depth, int):
        raise ValueError("max_depth tidak valid")
    base = safe_join(rel_path, root)
    depth = max(0, min(max_depth, 4))
    out = []
    if base.is_dir():
        for curp, dirs, files in _walk_visible(root, base):
            d = len(curp.relative_to(base).parts) if curp != base else 0
            if d >= depth:
                dirs[:] = []
            out += [rel_of(curp / n, root) + "/" for n in dirs]
            out += [rel_of(curp / n, root) for n in files]
            if len(out) >= MAX_ENTRIES:
                break
    return {"root": rel_of(base, root), "entries": out[:MAX_ENTRIES],
            "total_shown": len(out[:MAX_ENTRIES])}


def tool_verify_file(rel_path, root=None):
    root = Path(root or ROOT).resolve()
    p = safe_join(rel_path, root)
    if not p.is_file():
        return {"path": rel_of(p, root), "exists": False}
    size = p.stat().st_size
    if size > MAX_HASH_FILE:
        return {"path": rel_of(p, root), "exists": True, "size": size, "too_large": True}
    h = hashlib.sha256(); lines = 0; last = b""
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk); lines += chunk.count(b"\n"); last = chunk[-1:]
    if size and last != b"\n":
        lines += 1
    return {"path": rel_of(p, root), "exists": True, "size": size,
            "sha256_16": h.hexdigest()[:16], "lines": lines}


def tool_search_text(query, rel_path=".", root=None):
    root = Path(root or ROOT).resolve()
    if not isinstance(query, str) or not (1 <= len(query) <= MAX_QUERY):
        raise ValueError("query tidak valid")
    base = safe_join(rel_path, root)
    hits = []
    if base.is_file():
        files = [base] if base.suffix.lower() in TEXT_EXTS else []
    else:
        files = []
        for curp, _dirs, fs in _walk_visible(root, base):
            for fn in fs:
                if Path(fn).suffix.lower() in TEXT_EXTS:
                    files.append(curp / fn)
                if len(files) >= MAX_SCAN_FILES:
                    break
            if len(files) >= MAX_SCAN_FILES:
                break
    for fp in files:
        try:
            if fp.stat().st_size > MAX_SEARCH_FILE:
                continue
            with open(fp, encoding="utf-8", errors="ignore") as f:
                for i, line in enumerate(f, 1):
                    if query in line:
                        hits.append({"path": rel_of(fp, root), "line": i,
                                     "text": redact_line(line)})
                        if len(hits) >= MAX_HITS:
                            return {"hits": hits}
        except Exception:
            continue
    return {"hits": hits}


def tool_project_structure(root=None, project=None):
    root = Path(root or ROOT).resolve()
    project = Path(project or PROJECT).resolve()
    out = []
    if project.is_dir() and _inside(root, project):
        for curp, dirs, files in _walk_visible(root, project):
            out += [rel_of(curp / n, root) + "/" for n in dirs]
            out += [rel_of(curp / n, root) for n in files]
            if len(out) >= MAX_ENTRIES:
                break
    return {"entries": out[:MAX_ENTRIES]}


def tool_verity_hash(rel_path, root=None):
    root = Path(root or ROOT).resolve()
    p = safe_join(rel_path, root)
    if not p.is_file():
        return {"rel_path": rel_of(p, root), "exists": False}
    st = p.stat()
    if st.st_size > MAX_HASH_FILE:
        return {"rel_path": rel_of(p, root), "exists": True, "size": st.st_size, "too_large": True}
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return {"rel_path": rel_of(p, root), "exists": True, "sha256": h.hexdigest(),
            "size": st.st_size, "mtime": st.st_mtime}


def tool_recent_files(rel_path="rusa-ai", limit=20, root=None):
    root = Path(root or ROOT).resolve()
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("limit tidak valid")
    base = safe_join(rel_path, root)
    limit = max(1, min(limit, 100))
    items = []
    if base.is_dir():
        for curp, _dirs, files in _walk_visible(root, base):
            for fn in files:
                p = curp / fn
                try:
                    st = p.stat()
                except OSError:
                    continue
                items.append({"rel_path": rel_of(p, root), "size": st.st_size, "mtime": st.st_mtime})
            if len(items) >= MAX_SCAN_FILES:
                break
    items.sort(key=lambda x: x["mtime"], reverse=True)
    return {"count": min(len(items), limit), "files": items[:limit]}


def make_app():
    mcp = FastMCP("verity", host="127.0.0.1", port=int(os.environ.get("VERITY_PORT", "8100")))

    @mcp.tool()
    def verity_health() -> dict:
        return tool_health()

    @mcp.tool()
    def workspace_scan(rel_path: str = ".", max_depth: int = 2) -> dict:
        return tool_workspace_scan(rel_path, max_depth)

    @mcp.tool()
    def verify_file(rel_path: str) -> dict:
        return tool_verify_file(rel_path)

    @mcp.tool()
    def search_text(query: str, rel_path: str = ".") -> dict:
        return tool_search_text(query, rel_path)

    @mcp.tool()
    def project_structure() -> dict:
        return tool_project_structure()

    @mcp.tool()
    def verity_hash(rel_path: str) -> dict:
        return tool_verity_hash(rel_path)

    @mcp.tool()
    def recent_files(rel_path: str = "rusa-ai", limit: int = 20) -> dict:
        return tool_recent_files(rel_path, limit)

    return mcp


if __name__ == "__main__":
    if FastMCP is None:
        print("mcp SDK tidak tersedia", file=sys.stderr)
        sys.exit(1)
    app = make_app()
    app.run(transport="sse" if len(sys.argv) > 1 and sys.argv[1] == "sse" else "stdio")
