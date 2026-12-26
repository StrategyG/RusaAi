"""Fitur v1.2.0: chat deterministik, plugin MCP, skill lokal, preferensi lokal.

Semua status berasal dari kode/file nyata. Jawaban chat disusun dari
hasil route_task + policy_evaluate nyata, BUKAN model bahasa, kecuali
model lokal benar-benar tersedia dan teruji (saat ini hanya statusnya
yang dilaporkan; generate tidak dipanggil dari UI).
Preferensi saklar plugin/skill tersimpan lokal di file state mesin
pengguna (env WEBAPP_STATE_FILE, default ~/.rusaai-webapp/state.json).
Riwayat chat tersimpan di localStorage browser pengguna saja.
"""
import contextlib
import functools
import hashlib
import importlib.util
import json
import os
import re
import threading
import time
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows: kunci file antar-proses (modul Gemini Neon)
    fcntl = None

from .cross_process_lock import CrossProcessFileLock

BUNDLE_ROOT = Path(__file__).resolve().parent.parent
_LOCK = threading.RLock()
_LOCK_DEPTH = 0
_LOCK_FD = None
_LOCK_XPROC = None

PLUGIN_IDS = ("verity_mcp", "zero_cost_studio_mcp", "studio_bridge")
MODES = ("otomatis", "routing", "policy")

_TOOL_HINTS = (
    (("health", "kesehatan", "status komponen", "cek komponen"), "verity_health"),
    (("hash", "sha256", "checksum"), "verity_hash"),
    (("scan", "pindai workspace", "daftar file"), "workspace_scan"),
    (("cari teks", "search", "grep", "temukan teks"), "search_text"),
    (("struktur", "project structure", "pohon folder"), "project_structure"),
    (("file terbaru", "recent", "terakhir diubah"), "recent_files"),
    (("verifikasi file", "verify file", "cek file"), "verify_file"),
)


def infer_tool(message):
    low = message.casefold()
    for words, tool in _TOOL_HINTS:
        if any(w in low for w in words):
            return tool
    return None


def state_path():
    raw = os.environ.get("WEBAPP_STATE_FILE", "").strip()
    if raw:
        return Path(raw)
    return Path.home() / ".rusaai-webapp" / "state.json"


@contextlib.contextmanager
def state_lock():
    """Kunci muat-ubah-simpan state: antar-thread DAN antar-proses.

    Dua instans RusaAi pada file state sama tidak saling menimpa
    (lost-update): segmen load->save pemanggil wajib di dalam kunci
    ini. Reentrant untuk thread sama; flock (POSIX) dilepas otomatis
    OS bila proses dibunuh, jadi tidak ada kunci basi. Di Windows
    tanpa fcntl dipakai CrossProcessFileLock (file eksklusif +
    token kepemilikan; Windows nyata NOT VERIFIED). Jangan tahan
    kunci selama pemrosesan/inferensi lama; cukup segmen state.
    """
    global _LOCK_DEPTH, _LOCK_FD, _LOCK_XPROC
    with _LOCK:
        if _LOCK_DEPTH == 0:
            path = state_path()
            if fcntl is not None:
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    fd = os.open(str(path) + ".lock",
                                 os.O_WRONLY | os.O_CREAT, 0o600)
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX)
                    except OSError:
                        os.close(fd)
                        raise
                    _LOCK_FD = fd
                except OSError:
                    _LOCK_FD = None  # lanjut kunci thread saja
            else:
                # Windows/tanpa flock: kunci file eksklusif antar-proses.
                # Timeout naik sebagai error jujur, bukan lanjut tanpa
                # kunci (risiko lost-update dua instans).
                lock = CrossProcessFileLock(str(path) + ".xlock",
                                            timeout=10.0, stale_after=30.0)
                lock.acquire()
                _LOCK_XPROC = lock
        _LOCK_DEPTH += 1
        try:
            yield
        finally:
            _LOCK_DEPTH -= 1
            if _LOCK_DEPTH == 0 and _LOCK_FD is not None:
                try:
                    fcntl.flock(_LOCK_FD, fcntl.LOCK_UN)
                except OSError:
                    pass
                os.close(_LOCK_FD)
                _LOCK_FD = None
            if _LOCK_DEPTH == 0 and _LOCK_XPROC is not None:
                _LOCK_XPROC.release()
                _LOCK_XPROC = None


def state_locked(fn):
    """Dekorator: jalankan fungsi mutasi state di dalam state_lock."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with state_lock():
            return fn(*args, **kwargs)
    return wrapper


def load_state():
    path = state_path()
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return {"plugins": {}, "skills": {}}
    except OSError:
        raw = None
    if raw is not None:
        try:
            data = json.loads(raw.decode("utf-8"))
            if isinstance(data, dict):
                if not isinstance(data.get("plugins"), dict):
                    data["plugins"] = {}
                if not isinstance(data.get("skills"), dict):
                    data["skills"] = {}
                return data
            raise ValueError("state bukan objek JSON")
        except ValueError:
            pass
        # State rusak tidak dibuang diam-diam: salin ke
        # .corrupt-<hash isi> agar bisa dipulihkan manual, lalu mulai
        # dari state kosong. Nama per-hash: backup isi berbeda tidak
        # saling menimpa, isi sama tidak digandakan.
        try:
            digest = hashlib.sha256(raw).hexdigest()[:16]
            backup = Path(str(path) + ".corrupt-" + digest)
            fd = os.open(str(backup),
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw)
        except OSError:
            pass
    return {"plugins": {}, "skills": {}}


def save_state(state):
    path = state_path()
    with _LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp-%d-%d" % (os.getpid(),
                                                threading.get_ident()))
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
                     0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(state, ensure_ascii=False, indent=1))
                fh.flush()
                os.fsync(fh.fileno())
            tmp.replace(path)
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
            try:  # rename tahan mati-listrik: fsync direktori
                dfd = os.open(str(path.parent), os.O_RDONLY)
                try:
                    os.fsync(dfd)
                finally:
                    os.close(dfd)
            except OSError:
                pass
        finally:
            try:
                tmp.unlink()
            except OSError:
                pass
    return state


def plugin_enabled(plugin_id, state=None):
    state = state if state is not None else load_state()
    return bool(state.get("plugins", {}).get(plugin_id, True))


@state_locked
def set_plugin_enabled(plugin_id, enabled):
    if plugin_id not in PLUGIN_IDS:
        raise ValueError("plugin tidak dikenal")
    state = load_state()
    state["plugins"][plugin_id] = bool(enabled)
    return save_state(state)


def skill_enabled(skill_id, state=None):
    state = state if state is not None else load_state()
    return bool(state.get("skills", {}).get(skill_id, True))


def set_skill_enabled(skill_id, enabled):
    if not isinstance(skill_id, str) or not skill_id or len(skill_id) > 200:
        raise ValueError("skill tidak valid")
    if skill_id not in {s["id"] for s in list_skills()}:
        raise ValueError("skill tidak ditemukan")
    with state_lock():
        state = load_state()
        state["skills"][skill_id] = bool(enabled)
        return save_state(state)


def _model_candidates():
    raw = os.environ.get("RUSA_MODEL_PATH", "").strip()
    out = []
    if raw:
        p = Path(raw)
        out.append(p if p.is_absolute() else BUNDLE_ROOT / p)
    out.append(BUNDLE_ROOT / "models/qwen2.5-1.5b-instruct-q4_k_m.gguf")
    out.append(Path("/srv/vps_data/models/qwen2.5-1.5b-instruct-q4_k_m.gguf"))
    return out


_INFERENCE_LOCK = threading.Lock()
_MODEL_SINGLETON = {"instance": None, "path": None}
# Pabrik model dapat diganti tes (fake model berlabel tes, bukan bukti pasar).
model_factory = None


def _get_model(path):
    if _MODEL_SINGLETON["instance"] is None or _MODEL_SINGLETON["path"] != str(path):
        if model_factory is not None:
            inst = model_factory(str(path))
        else:
            from rusa_ai.local_model import LocalGGUFModel
            timeout = float(os.environ.get("RUSA_CHAT_TIMEOUT_SEC", "120"))
            inst = LocalGGUFModel(str(path),
                                  inference_timeout_sec=max(30.0, min(timeout, 600.0)))
        _MODEL_SINGLETON.update(instance=inst, path=str(path))
    return _MODEL_SINGLETON["instance"]


def generate_chat_answer(message, fallback, evidence=None):
    from webapp import antihalu, mtva
    # MTVA: gerbang MENAHAN jawaban faktual tanpa bukti (ABSTAIN/REJECT),
    # bukan sekadar label — pelajaran PR #146 halu naik 15%->20%.
    gerbang = mtva.decide(message, evidence=evidence)
    if gerbang.get("deterministik"):
        return gerbang["deterministik"] + "\n\n[Hitungan deterministik matematika — bukan tebakan model.]", "matematika_deterministik"
    if gerbang.get("jawaban_pasti"):
        return gerbang["jawaban_pasti"], gerbang.get("sumber_jalur", "kasir")
    if gerbang["decision"] in ("ABSTAIN", "REJECT"):
        return mtva.ABSTAIN_TEXT, "mtva_" + gerbang["decision"].lower()
    """(jawaban, sumber). Model GGUF bila file+runtime ada; selain itu
    fallback deterministik jujur. Satu inferensi: lock non-blocking,
    sibuk/gagal/timeout -> fallback berlabel, tidak pernah klaim model."""
    found = next((p for p in _model_candidates() if p.is_file()), None)
    if not found or importlib.util.find_spec("llama_cpp") is None:
        return fallback, "demo_deterministik"
    if not _INFERENCE_LOCK.acquire(blocking=False):
        return fallback + "\n\n(Model lokal sibuk: satu inferensi berjalan; jawaban demo deterministik.)", "demo_deterministik_sibuk"
    try:
        text = _get_model(found).generate(
            antihalu.SYSTEM_PROMPT + "\n\n" + message,
            max_tokens=256, temperature=0.0)
        text = (text or "").strip()
        if not text:
            raise ValueError("model mengembalikan teks kosong")
        # Echo-check Kasir: angka keluaran model wajib berasal dari pesan
        # pengguna; angka baru seolah fakta -> tolak, fallback jujur.
        from webapp import kasir as _kasir
        if not _kasir.echo_check(text, message):
            return fallback + "\n\n(Jawaban model ditolak echo-check: memuat angka yang tidak berasal dari pesan Anda.)", "kasir_echo_check_tolak"
        if gerbang["decision"] == "VERIFY":
            text += ("\n\n[MTVA VERIFY — belum terverifikasi (risiko %s, "
                     "skor bukti %.2f, kepercayaan Bayesian %.2f, peluang "
                     "terima Monte Carlo %.0f%%). Wajib cek sumber resmi.]"
                     % (gerbang.get("risiko", "sedang"),
                        gerbang["evidence"]["score"],
                        gerbang["trust_bayesian"],
                        gerbang["monte_carlo_acceptance"] * 100))
        return text, "model_gguf_lokal"
    except Exception as e:
        _MODEL_SINGLETON.update(instance=None, path=None)
        return fallback + "\n\n(Model lokal gagal: %s; jawaban demo deterministik.)" % type(e).__name__, "demo_deterministik_gagal_model"
    finally:
        _INFERENCE_LOCK.release()


def model_status():
    """Status model lokal jujur, tanpa memuat/menjalankan model."""
    found = next((p for p in _model_candidates() if p.is_file()), None)
    runtime = importlib.util.find_spec("llama_cpp") is not None
    if found and runtime:
        return {"status": "TERSEDIA", "ok": True,
                "detail": "model GGUF lokal terhubung ke chat; jawaban "
                          "berlabel sumber model_gguf_lokal, fallback demo "
                          "jujur bila model sibuk/gagal"}
    missing = []
    if not found:
        missing.append("file model GGUF tidak ditemukan")
    if not runtime:
        missing.append("runtime llama_cpp tidak terpasang")
    return {"status": "NOT VERIFIED", "ok": False,
            "detail": "model lokal belum terhubung: " + "; ".join(missing) +
                      ". Jawaban chat adalah jawaban deterministik RusaAi "
                      "(routing + policy nyata), bukan model bahasa."}


def compose_answer(message, mode, decision, policy, model, plugins_on,
                   skills_on):
    tier = decision.get("tier", "?")
    if not decision.get("allowed") and decision.get("requires_approval"):
        verdict, nxt = "PERLU PERSETUJUAN", (
            "Langkah berikutnya: minta persetujuan manusia eksplisit sebelum "
            "aksi tulis/edit dijalankan. Saya tidak mengeksekusinya dari chat.")
    elif not decision.get("allowed"):
        verdict, nxt = "DITOLAK", (
            "Langkah berikutnya: ubah permintaan menjadi operasi read-only "
            "yang aman, atau tangani sendiri di luar router otonom.")
    elif tier == "T2":
        verdict, nxt = "DIIZINKAN (perencanaan)", (
            "Langkah berikutnya: pecah jadi langkah read-only kecil, lalu "
            "uji tiap langkah lewat panel routing/policy di dashboard.")
    else:
        verdict, nxt = "DIIZINKAN", (
            "Langkah berikutnya: jalankan tool read-only terkait lewat "
            "plugin MCP yang aktif; chat ini memutuskan rute/policy, "
            "tidak mengeksekusi tool sendiri.")
    lines = [
        "Hasil penilaian RusaAi untuk pesan Anda: %s (tier %s)." % (verdict, tier),
        "Alasan router: %s (rule %s)." % (decision.get("reason", "-"),
                                          decision.get("rule_id", "-")),
    ]
    if decision.get("tool"):
        lines.append("Tool terkait yang terdeteksi: %s." % decision["tool"])
    if policy:
        lines.append("Policy Zero-Cost Studio (lokal uji): %s — %s (rule %s)."
                     % (policy.get("decision", "?"), policy.get("reason", "-"),
                        policy.get("rule_id", "-")))
    elif mode == "policy":
        lines.append("Policy: tidak ada tool spesifik terdeteksi dari pesan, "
                     "jadi evaluasi policy tool tidak dijalankan.")
    lines.append(nxt)
    lines.append("Plugin aktif: %d · skill aktif (preferensi lokal): %d · "
                 "biaya Rp0." % (plugins_on, skills_on))
    lines.append(model["detail"])
    return "\n\n".join(lines)


def _skill_dirs():
    raw = os.environ.get("WEBAPP_SKILL_DIRS", "").strip()
    if raw:
        return [Path(p) for p in raw.split(os.pathsep) if p.strip()]
    return [Path.home() / "workspace" / "custom-skills",
            Path("/opt/muse/skills"),
            BUNDLE_ROOT / "skills"]


def _parse_skill(path, source):
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    name, desc = None, None
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            for line in text[3:end].splitlines():
                m = re.match(r"\s*(name|description)\s*:\s*(.+)", line)
                if m:
                    val = m.group(2).strip().strip("\"'")
                    if m.group(1) == "name":
                        name = val
                    else:
                        desc = val
    body = re.sub(r"^---.*?---", "", text, count=1, flags=re.S).strip()
    if not name:
        m = re.search(r"^#\s+(.+)", body, re.M)
        name = m.group(1).strip() if m else path.parent.name
    if not desc:
        for para in re.split(r"\n\s*\n", body):
            para = re.sub(r"^#.*$", "", para, flags=re.M).strip()
            para = " ".join(para.split())
            if len(para) >= 20:
                desc = para
                break
    return {"id": "%s:%s" % (source, path.parent.name),
            "name": name[:160], "description": (desc or "")[:400],
            "source": source, "_path": str(path)}


_SKILL_CACHE = {"at": 0.0, "dirs": None, "items": []}


def list_skills(query=""):
    # Cache parse SKILL.md 5 detik (chat tidak memindai ulang semua
    # file tiap pesan); saklar enabled selalu dibaca segar dari state.
    state = load_state()
    dirs = tuple(str(d) for d in _skill_dirs())
    now = time.monotonic()
    if _SKILL_CACHE["dirs"] != dirs or now - _SKILL_CACHE["at"] > 30:
        items, seen = [], set()
        for base in _skill_dirs():
            if not base.is_dir():
                continue
            source = ("custom" if "custom-skills" in str(base)
                      else "sistem" if str(base).startswith("/opt")
                      else "bundle")
            for skill_md in sorted(base.glob("*/SKILL.md"))[:300]:
                item = _parse_skill(skill_md, source)
                if not item or item["id"] in seen:
                    continue
                seen.add(item["id"])
                items.append(item)
        _SKILL_CACHE.update(at=now, dirs=dirs, items=items)
    out = []
    for item in _SKILL_CACHE["items"]:
        copy = dict(item)
        copy["enabled"] = skill_enabled(copy["id"], state)
        out.append(copy)
    q = (query or "").casefold().strip()
    if q:
        out = [s for s in out if q in s["name"].casefold()
               or q in s["description"].casefold() or q in s["id"].casefold()]
    return out


def skill_detail(skill_id):
    for item in list_skills():
        if item["id"] == skill_id:
            try:
                text = Path(item["_path"]).read_text(
                    encoding="utf-8", errors="ignore")
            except OSError:
                return None
            out = {k: v for k, v in item.items() if not k.startswith("_")}
            out["summary"] = text[:4000]
            out["truncated"] = len(text) > 4000
            return out
    return None


def public_skills(query=""):
    return [{k: v for k, v in s.items() if not k.startswith("_")}
            for s in list_skills(query)]


REASONING_LEVELS = {
    "lokal": {"label": "Lokal saja", "max_tokens": None},
    "standar": {"label": "Reasoning standar", "max_tokens": 1024},
    "lebih_besar": {"label": "Reasoning lebih besar", "max_tokens": 4096},
}


def big_model_status():
    """Status reasoning model besar (hybrid.py) tanpa membocorkan kunci."""
    url = os.environ.get("RUSA_BIG_MODEL_URL", "").strip()
    model = os.environ.get("RUSA_BIG_MODEL", "").strip()
    configured = url.startswith("https://") and bool(model)
    return {
        "configured": configured,
        "status": "TERKONFIGURASI" if configured else "BLOCKED_NEEDS_BIG_MODEL",
        "model": model[:128] or None,
        "env_url": "RUSA_BIG_MODEL_URL",
        "env_model": "RUSA_BIG_MODEL",
        "env_kunci": "RUSA_BIG_MODEL_API_KEY",
        "reasoning_levels": [
            {"id": k, "label": v["label"], "max_tokens": v["max_tokens"]}
            for k, v in REASONING_LEVELS.items()],
        "api_key_configured": bool(os.environ.get("RUSA_BIG_MODEL_API_KEY", "").strip()),
        "detail": ("model besar terkonfigurasi lewat env; dipanggil hanya "
                   "untuk tugas kompleks/keyakinan lokal rendah, paket "
                   "teredaksi, tidak mengeksekusi tool" if configured else
                   "model besar belum terkonfigurasi (set RUSA_BIG_MODEL_URL "
                   "https + RUSA_BIG_MODEL lewat env); chat lokal tetap jalan"),
    }
