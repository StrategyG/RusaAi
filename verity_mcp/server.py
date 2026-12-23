# MCP Verity: server verifikasi lokal RusaAi (FastMCP).
# Transport: stdio (default, untuk Antigravity) atau SSE port 8100 (argumen "sse").
import os, sys, hashlib, time
from pathlib import Path

ROOT = Path(os.environ.get("RUSA_WORKSPACE", "/srv/vps_data/workspace")).resolve()
PROJECT = Path(os.environ.get("RUSA_PROJECT", str(ROOT / "rusa-ai"))).resolve()
STARTED = time.time()
PRUNE = {"node_modules", ".venv", ".git", "__pycache__", ".cache", "cache"}
NL = bytes([10])

try:
    from mcp.server.fastmcp import FastMCP
except Exception:
    FastMCP = None


def safe_join(rel):
    rel = str(rel or ".")
    p = Path(rel)
    target = (p if p.is_absolute() else ROOT / p).resolve()
    if target != ROOT and ROOT not in target.parents:
        raise ValueError("Path di luar sandbox workspace: " + str(rel))
    return target


def rel_of(p):
    try:
        return str(Path(p).resolve().relative_to(ROOT))
    except Exception:
        return str(p)


def make_app():
    mcp = FastMCP("verity", host="127.0.0.1", port=int(os.environ.get("VERITY_PORT", "8100")))

    @mcp.tool()
    def verity_health() -> dict:
        # Status kesehatan Verity dan root sandbox.
        return {"status": "ok", "server": "verity", "workspace_root": str(ROOT), "project": str(PROJECT), "uptime_sec": round(time.time() - STARTED, 1)}

    @mcp.tool()
    def workspace_scan(rel_path: str = ".", max_depth: int = 2) -> dict:
        # Pindai struktur workspace dengan batas kedalaman dan jumlah entri.
        base = safe_join(rel_path)
        depth = max(0, min(int(max_depth), 4))
        out = []
        if base.is_dir():
            for cur, dirs, files in os.walk(base):
                dirs[:] = [d for d in sorted(dirs) if d not in PRUNE and not d.startswith("antigravity-app") and ".bak-pre242" not in d]
                curp = Path(cur).resolve()
                d = len(curp.relative_to(base).parts) if curp != base else 0
                if d >= depth:
                    dirs[:] = []
                for name in sorted(dirs):
                    out.append(rel_of(Path(cur) / name) + "/")
                for name in sorted(files):
                    out.append(rel_of(Path(cur) / name))
                if len(out) >= 200:
                    break
        return {"root": rel_of(base), "entries": out[:200], "total_shown": len(out[:200])}

    @mcp.tool()
    def verify_file(rel_path: str) -> dict:
        # Verifikasi satu berkas: ukuran, sha256 pendek, jumlah baris.
        p = safe_join(rel_path)
        if not p.is_file():
            return {"path": rel_of(p), "exists": False}
        data = p.read_bytes()
        lines = data.count(NL) + (0 if (not data or data.endswith(NL)) else 1)
        return {"path": rel_of(p), "exists": True, "size": len(data), "sha256_16": hashlib.sha256(data).hexdigest()[:16], "lines": lines}

    @mcp.tool()
    def search_text(query: str, rel_path: str = ".") -> dict:
        # Cari teks di berkas teks workspace, hasil dibatasi.
        base = safe_join(rel_path)
        hits = []
        exts = {".md", ".py", ".toml", ".json", ".txt", ".yml", ".yaml"}
        if base.is_file():
            files = [base]
        else:
            files = []
            for cur, dirs, fs in os.walk(base):
                dirs[:] = [d for d in dirs if d not in PRUNE and not d.startswith("antigravity-app") and ".bak-pre242" not in d]
                for fn in fs:
                    if Path(fn).suffix.lower() in exts:
                        files.append(Path(cur) / fn)
        for fp in files:
            try:
                for i, line in enumerate(fp.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if query in line:
                        hits.append({"path": rel_of(fp), "line": i, "text": line.strip()[:160]})
                        if len(hits) >= 50:
                            return {"query": query, "hits": hits}
            except Exception:
                continue
        return {"query": query, "hits": hits}

    @mcp.tool()
    def project_structure() -> dict:
        # Struktur proyek rusa-ai saat ini.
        out = []
        if PROJECT.is_dir():
            for cur, dirs, files in os.walk(PROJECT):
                dirs[:] = sorted([d for d in dirs if d not in PRUNE])
                for name in sorted(dirs):
                    out.append(rel_of(Path(cur) / name) + "/")
                for name in sorted(files):
                    out.append(rel_of(Path(cur) / name))
        return {"project": str(PROJECT), "entries": out[:200]}

    @mcp.tool()
    def verity_hash(rel_path: str) -> dict:
        """SHA-256, ukuran, dan mtime satu berkas di dalam sandbox workspace."""
        p = safe_join(rel_path)
        if not os.path.isfile(p):
            return {"rel_path": rel_path, "exists": False}
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        st = os.stat(p)
        return {"rel_path": rel_path, "exists": True, "sha256": h.hexdigest(), "size": st.st_size, "mtime": st.st_mtime}

    @mcp.tool()
    def recent_files(rel_path: str = "rusa-ai", limit: int = 20) -> dict:
        """Berkas terbaru di subfolder workspace, urut mtime desc, dibatasi."""
        root = safe_join(rel_path)
        limit = max(1, min(int(limit or 20), 100))
        skip = {".venv", ".git", "__pycache__", "node_modules", ".cache"}
        items = []
        if os.path.isdir(root):
            for cur, dirs, files in os.walk(root):
                dirs[:] = [d for d in dirs if d not in skip]
                for fn in files:
                    p = os.path.join(cur, fn)
                    try:
                        st = os.stat(p)
                    except OSError:
                        continue
                    items.append({"rel_path": os.path.relpath(p, ROOT), "size": st.st_size, "mtime": st.st_mtime})
        items.sort(key=lambda x: x["mtime"], reverse=True)
        return {"rel_path": rel_path, "count": min(len(items), limit), "files": items[:limit]}

    return mcp


if __name__ == "__main__":
    if FastMCP is None:
        print("mcp SDK tidak tersedia", file=sys.stderr)
        sys.exit(1)
    app = make_app()
    if len(sys.argv) > 1 and sys.argv[1] == "sse":
        app.run(transport="sse")
    else:
        app.run(transport="stdio")
