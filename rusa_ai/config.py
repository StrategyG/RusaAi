# Konfigurasi RusaAi: semua lokal, tanpa rahasia di repo.
import os

def _default_workspace_root():
    # VPS lama memakai /srv/vps_data/workspace; di mesin lain (PC pengguna,
    # CI) path itu tidak ada dan tidak bisa dibuat, jadi jatuh ke direktori
    # kerja saat ini. Env RUSA_WORKSPACE selalu menang.
    vps = "/srv/vps_data/workspace"
    return vps if os.path.isdir(vps) else os.getcwd()


WORKSPACE_ROOT = os.environ.get("RUSA_WORKSPACE") or _default_workspace_root()
PROJECT_ROOT = os.environ.get("RUSA_PROJECT", os.path.join(WORKSPACE_ROOT, "rusa-ai"))
VERITY_HOST = os.environ.get("VERITY_HOST", "127.0.0.1")
VERITY_PORT = int(os.environ.get("VERITY_PORT", "8100"))
VERITY_SSE_URL = f"http://{VERITY_HOST}:{VERITY_PORT}/sse"
VPS_MCP_URL = os.environ.get("VPS_MCP_URL", "http://127.0.0.1:8000/sse")
MAX_SCAN_DEPTH = 4
MAX_ENTRIES = 200
MAX_SEARCH_HITS = 50
