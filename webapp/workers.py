"""Task engine lokal + chat orchestrator/worker sub-chat (v1.4.0).

Sumber kebenaran status tugas adalah task engine backend lokal ini,
bukan percakapan: tiap tugas punya ID, parent/dependency, owner,
versi, timeout, retry, kunci idempotensi, dan riwayat transisi
beralasan+waktu. Chat orchestrator/worker hanya tampilan di atasnya.
Browser tidak pernah langsung ke MCP VPS; koneksi MCP digerbangi
backend lokal (webapp/remote_mcp.py, token dari env, timeout).

State machine eksplisit (field ``state``; field ``status`` Indonesia
dipertahankan untuk UI lama):
  queued -> running -> review -> completed
  queued/running/review -> blocked/failed/canceled
  blocked/failed -> queued (retry) ; running -> queued (antre
  inferensi/pemulihan) ; completed/canceled terminal.
Transisi tidak sah ditolak server. Tugas ``running`` yang ditemukan
sesudah restart (tidak dikenal proses ini) dipulihkan ke ``blocked``
dengan alasan tercatat, bukan dianggap selesai.

Aturan lain yang ditegakkan di sini (bukan hanya UI):
- WIP maksimal 3 tugas aktif; inferensi lokal bersamaan maksimal 1
  dengan antrean transparan (terpisah dari WIP worker).
- Produsen tidak meloloskan hasil sendiri; tanpa reviewer QC
  independen tugas ``blocked``, bukan ``completed``.
- Handoff wajib bukti + versi + pemilik.
- Worker sub-chat LOKAL deterministik; bukan agent eksternal.
"""
import threading
import time
import uuid

from . import __version__ as APP_VERSION
from .features import load_state, save_state

MAX_WIP = 3
MAX_INFERENCE = 1
MAX_WORKERS = 50
MAX_MESSAGES = 600
DEFAULT_TIMEOUT_SEC = 120
DEFAULT_MAX_RETRIES = 2
WORKER_STATUSES = ("siap", "berjalan", "menunggu", "selesai", "terblokir",
                   "arsip")
TASK_STATUSES = ("antre", "berjalan", "menunggu_qc", "selesai", "revisi",
                 "terblokir", "gagal", "dibatalkan")
TASK_STATES = ("queued", "running", "blocked", "review", "completed",
               "failed", "canceled")
STATE_TO_LEGACY = {"queued": "antre", "running": "berjalan",
                   "blocked": "terblokir", "review": "menunggu_qc",
                   "completed": "selesai", "failed": "gagal",
                   "canceled": "dibatalkan"}
LEGACY_TO_STATE = {"antre": "queued", "berjalan": "running",
                   "menunggu_qc": "review", "selesai": "completed",
                   "revisi": "blocked", "terblokir": "blocked",
                   "gagal": "failed", "dibatalkan": "canceled"}
ALLOWED_TRANSITIONS = {
    "queued": {"running", "blocked", "failed", "canceled"},
    "running": {"queued", "review", "completed", "blocked", "failed",
                "canceled"},
    "review": {"completed", "blocked", "canceled"},
    "blocked": {"queued", "running", "review", "completed", "failed",
                "canceled"},
    "failed": {"queued", "canceled"},
    "completed": set(),
    "canceled": set(),
}

# Set minimal jujur: struktur 8 worker lama tidak terbukti di disk
# bundle, jadi bawaan hanya tiga peran inti yang bisa diubah user.
DEFAULT_WORKERS = (
    {"name": "Produksi", "role": "produsen",
     "charter": "Mengerjakan tugas produksi; hasil wajib handoff berbukti "
                "dan melewati QC terpisah sebelum lolos."},
    {"name": "QC", "role": "qc",
     "charter": "Menilai handoff worker lain dengan kriteria eksplisit; "
                "tidak meloloskan hasil sendiri."},
    {"name": "Marketing", "role": "marketing",
     "charter": "Menyiapkan materi/distribusi; klaim hanya dari bukti "
                "nyata tercatat, tanpa janji hasil."},
)

_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()
_INFERENCE_ACTIVE = {}   # task_id -> started epoch (maks 1)
_KNOWN_RUNNING = set()   # tugas running yang dibuat proses ini


def _now():
    return int(time.time())


def _id(prefix):
    return prefix + uuid.uuid4().hex[:10]


def _set_state(task, new_state, reason, legacy=None):
    """Transisi state machine tervalidasi + alasan + waktu + versi."""
    old = task.get("state")
    if old is not None and new_state not in ALLOWED_TRANSITIONS.get(old, set()):
        raise ValueError("transisi tugas tidak sah: %s -> %s" % (old, new_state))
    task["state"] = new_state
    task["status"] = legacy or STATE_TO_LEGACY[new_state]
    task["status_reason"] = reason
    task["waiting_for"] = None
    task["version"] = int(task.get("version") or 0) + 1
    task.setdefault("transitions", []).append(
        {"from": old, "to": new_state, "reason": reason, "at": _now()})
    task["transitions"] = task["transitions"][-100:]
    if new_state == "running":
        _KNOWN_RUNNING.add(task["id"])
        task["started_at"] = _now()
    else:
        _KNOWN_RUNNING.discard(task["id"])
    if new_state in ("completed", "failed", "canceled"):
        task["finished_at"] = _now()


def _migrate_task(task):
    task.setdefault("parent_id", None)
    task.setdefault("depends_on", [])
    task.setdefault("owner_id", task.get("worker_id"))
    task.setdefault("owner_name", task.get("worker_name"))
    task.setdefault("timeout_sec", DEFAULT_TIMEOUT_SEC)
    task.setdefault("retry_count", 0)
    task.setdefault("max_retries", DEFAULT_MAX_RETRIES)
    task.setdefault("idempotency_key", None)
    task.setdefault("waiting_for", None)
    task.setdefault("status_reason", None)
    task.setdefault("app_version", APP_VERSION)
    if not task.get("state"):
        task["state"] = LEGACY_TO_STATE.get(task.get("status"), "queued")
        task.setdefault("version", 1)
        task.setdefault("transitions", [{
            "from": None, "to": task["state"],
            "reason": "migrasi state lama ke task engine v1.4.0",
            "at": task.get("created_at") or _now()}])
    task.setdefault("transitions", [])
    task.setdefault("version", 1)
    return task


def _recover_running(orch):
    """Tugas running dari proses sebelumnya -> blocked beralasan."""
    recovered = []
    for task in orch["tasks"]:
        if task.get("state") == "running" \
                and task["id"] not in _KNOWN_RUNNING \
                and task["id"] not in _INFERENCE_ACTIVE:
            _set_state(task, "blocked",
                       "pemulihan restart: tugas running saat server "
                       "berhenti; tidak dianggap selesai, perlu retry "
                       "operator")
            task["waiting_for"] = "retry operator sesudah restart"
            recovered.append(task["id"])
    return recovered


def _orch(state):
    orch = state.setdefault("orchestrator", {})
    orch.setdefault("workers", [])
    orch.setdefault("tasks", [])
    if not orch.get("seeded"):
        for spec in DEFAULT_WORKERS:
            orch["workers"].append({
                "id": _id("w"), "name": spec["name"], "role": spec["role"],
                "charter": spec["charter"], "status": "siap",
                "archived": False, "created_at": _now(), "messages": []})
        orch["seeded"] = True
    for task in orch["tasks"]:
        _migrate_task(task)
    _recover_running(orch)
    return orch


def recover_on_startup():
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        save_state(state)
        return {"ok": True,
                "blocked": [t["id"] for t in orch["tasks"]
                            if t.get("state") == "blocked"]}


def _find_worker(orch, worker_id):
    for w in orch["workers"]:
        if w["id"] == worker_id:
            return w
    return None


def _find_task(orch, task_id):
    for t in orch["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def _active_tasks(orch):
    return [t for t in orch["tasks"] if t.get("state") == "running"]


def _deps_completed(orch, task):
    by_id = {t["id"]: t for t in orch["tasks"]}
    return all(by_id.get(d, {}).get("state") == "completed"
               for d in task.get("depends_on") or [])


def _refresh_worker_status(orch, worker):
    if worker.get("archived"):
        worker["status"] = "arsip"
        return
    mine = [t for t in orch["tasks"] if t["worker_id"] == worker["id"]]
    states = [t.get("state") for t in mine]
    if "running" in states:
        worker["status"] = "berjalan"
    elif any(s in ("queued", "review") for s in states):
        worker["status"] = "menunggu"
    elif any(s in ("blocked", "failed") for s in states):
        worker["status"] = "terblokir"
    elif mine and all(s == "completed" for s in states[-3:]):
        worker["status"] = "selesai"
    else:
        worker["status"] = "siap"


def _promote_queue(orch):
    """Naikkan tugas queued ke running selama slot WIP bebas (FIFO).

    Tugas yang dependency-nya belum completed tetap queued dengan
    waiting_for tercatat.
    """
    promoted = []
    for task in orch["tasks"]:
        if task.get("state") == "queued" and task.get("depends_on") \
                and not _deps_completed(orch, task):
            task["waiting_for"] = "dependency selesai: " + ", ".join(
                task["depends_on"])
    while len(_active_tasks(orch)) < MAX_WIP:
        nxt = next((t for t in orch["tasks"]
                    if t.get("state") == "queued"
                    and t.get("waiting_for") != "inferensi lokal bebas"
                    and _deps_completed(orch, t)), None)
        if nxt is None:
            break
        _set_state(nxt, "running", "slot WIP bebas; tugas dipromosikan "
                                   "dari antrean")
        promoted.append(nxt["id"])
    return promoted


def _next_action(task):
    if task is None:
        return "siap menerima tugas dari Orchestrator"
    return {
        "queued": "menunggu slot WIP/dependency/inferensi, lalu diproses",
        "running": "proses tugas (inferensi lokal maks 1 bersamaan)",
        "review": "minta QC worker terpisah",
        "blocked": "selesaikan yang ditunggu, lalu retry",
        "failed": "retry bila jatah retry tersisa",
        "completed": "tidak ada; handoff sudah lolos",
        "canceled": "tidak ada; tugas dibatalkan",
    }.get(task.get("state"), "periksa status tugas")


def _public_worker(orch, worker):
    mine = [t for t in orch["tasks"] if t["worker_id"] == worker["id"]]
    active = next((t for t in mine if t.get("state") in
                   ("running", "queued", "review", "blocked", "failed")),
                  None)
    latest = mine[-1] if mine else None
    focus = active or latest
    evidence = None
    for t in reversed(mine):
        ev = (t.get("handoff") or {}).get("evidence")
        if ev:
            evidence = {k: ev.get(k) for k in
                        ("tier", "verdict", "rule_id", "policy_decision",
                         "jalur", "app_version", "processed_at")}
            evidence["task_id"] = t["id"]
            break
    return {
        "id": worker["id"], "name": worker["name"], "role": worker["role"],
        "charter": worker["charter"], "status": worker["status"],
        "archived": bool(worker.get("archived")),
        "active_task": ({"id": active["id"], "task": active["task"],
                         "status": active["status"],
                         "state": active.get("state")} if active else None),
        # Kartu worker P1: alasan, yang ditunggu, bukti, tindakan.
        "status_reason": focus.get("status_reason") if focus else
                         "belum ada tugas",
        "waiting_for": focus.get("waiting_for") if focus else None,
        "last_evidence": evidence,
        "next_action": _next_action(focus),
        "task_counts": {s: sum(1 for t in mine if t["status"] == s)
                        for s in TASK_STATUSES},
        "state_counts": {s: sum(1 for t in mine if t.get("state") == s)
                         for s in TASK_STATES},
        "message_count": len(worker.get("messages", [])),
    }


def _public_task(task):
    return {k: task.get(k) for k in
            ("id", "worker_id", "worker_name", "owner_id", "owner_name",
             "parent_id", "depends_on", "task", "kind", "status", "state",
             "version", "app_version", "timeout_sec", "retry_count",
             "max_retries", "idempotency_key", "status_reason",
             "waiting_for", "transitions",
             "created_at", "started_at", "finished_at", "handoff", "qc")}


def workers_payload():
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        for w in orch["workers"]:
            _refresh_worker_status(orch, w)
        save_state(state)
        queued = [t for t in orch["tasks"] if t.get("state") == "queued"]
        return {
            "ok": True,
            "model": "task engine lokal + chat orchestrator/worker",
            "engine": {
                "states": list(TASK_STATES),
                "transitions": {k: sorted(v) for k, v in
                                ALLOWED_TRANSITIONS.items()},
                "source_of_truth": "task engine backend lokal, bukan chat",
                "mcp_gateway": "browser tidak langsung ke MCP VPS; "
                               "backend lokal gerbang koneksi MCP",
            },
            "wip": {"active": len(_active_tasks(orch)), "max": MAX_WIP,
                    "queued": len(queued)},
            "inference": {
                "active": len(_INFERENCE_ACTIVE), "max": MAX_INFERENCE,
                "active_task_ids": sorted(_INFERENCE_ACTIVE),
                "queued": [{"id": t["id"], "reason": t.get("status_reason"),
                            "waiting_for": t.get("waiting_for")}
                           for t in queued],
                "note": "inferensi lokal maks 1 bersamaan, terpisah "
                        "dari WIP worker maks 3; antrean transparan",
            },
            "workers": [_public_worker(orch, w) for w in orch["workers"]],
            "tasks": [_public_task(t) for t in orch["tasks"][-50:]],
            "note": "Worker adalah sub-chat lokal RusaAi dengan state "
                    "lokal; pemrosesan deterministik lokal selama model/"
                    "agent eksternal belum terhubung.",
        }


def worker_detail(worker_id, limit=None, offset=0):
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        worker = _find_worker(orch, worker_id)
        if worker is None:
            return None
        _refresh_worker_status(orch, worker)
        save_state(state)
        messages = worker.get("messages", [])
        if limit is None:
            page = messages[-MAX_MESSAGES:]
            offset = max(0, len(messages) - len(page))
        else:
            limit = max(1, min(100, int(limit)))
            offset = max(0, int(offset))
            page = messages[offset:offset + limit]
        return {"ok": True, "worker": _public_worker(orch, worker),
                "messages": page,
                "message_total": len(messages),
                "message_offset": offset,
                "message_limit": len(page),
                "has_more": offset + len(page) < len(messages),
                "tasks": [_public_task(t) for t in orch["tasks"]
                          if t["worker_id"] == worker_id][-50:]}


def create_worker(name, role, charter):
    name = (name or "").strip()
    role = (role or "").strip().lower()
    charter = (charter or "").strip()
    if not name or len(name) > 64:
        raise ValueError("nama worker wajib, maks 64 karakter")
    if not role or len(role) > 32:
        raise ValueError("peran worker wajib, maks 32 karakter")
    if len(charter) > 500:
        raise ValueError("charter maks 500 karakter")
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        if len(orch["workers"]) >= MAX_WORKERS:
            raise ValueError("jumlah worker mencapai batas %d" % MAX_WORKERS)
        if any(w["name"].casefold() == name.casefold()
               and not w.get("archived") for w in orch["workers"]):
            raise ValueError("nama worker aktif sudah dipakai: %s" % name)
        worker = {"id": _id("w"), "name": name, "role": role,
                  "charter": charter or "(charter belum ditulis user)",
                  "status": "siap", "archived": False,
                  "created_at": _now(), "messages": []}
        orch["workers"].append(worker)
        save_state(state)
        return {"ok": True, "worker": _public_worker(orch, worker)}


def archive_worker(worker_id, archived):
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        worker = _find_worker(orch, worker_id)
        if worker is None:
            raise ValueError("worker tidak ditemukan")
        if archived and any(t["worker_id"] == worker_id and
                            t.get("state") in ("running", "queued",
                                               "review", "blocked")
                            for t in orch["tasks"]):
            raise ValueError("worker masih punya tugas aktif/antre; "
                             "selesaikan dulu sebelum diarsipkan")
        worker["archived"] = bool(archived)
        _refresh_worker_status(orch, worker)
        save_state(state)
        return {"ok": True, "worker": _public_worker(orch, worker)}


def delete_worker(worker_id):
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        worker = _find_worker(orch, worker_id)
        if worker is None:
            raise ValueError("worker tidak ditemukan")
        if any(t["worker_id"] == worker_id and
               t.get("state") in ("running", "queued", "review", "blocked")
               for t in orch["tasks"]):
            raise ValueError("worker masih punya tugas belum tuntas; "
                             "arsipkan/selesaikan dulu sebelum dihapus")
        orch["workers"] = [w for w in orch["workers"]
                           if w["id"] != worker_id]
        save_state(state)
        return {"ok": True, "deleted": worker_id}


def assign_task(worker_id, task_text, parent_id=None, depends_on=None,
                timeout_sec=None, max_retries=None, idempotency_key=None):
    task_text = (task_text or "").strip()
    if not task_text or len(task_text) > 2000:
        raise ValueError("tugas wajib teks, maks 2000 karakter")
    depends_on = list(depends_on or [])
    if len(depends_on) > 20 or not all(isinstance(d, str) and d
                                        for d in depends_on):
        raise ValueError("depends_on harus daftar task ID maks 20")
    if parent_id is not None and not isinstance(parent_id, str):
        raise ValueError("parent_id tidak valid")
    timeout_sec = DEFAULT_TIMEOUT_SEC if timeout_sec is None else timeout_sec
    max_retries = DEFAULT_MAX_RETRIES if max_retries is None else max_retries
    if not isinstance(timeout_sec, (int, float)) or isinstance(timeout_sec, bool) \
            or not (0 < timeout_sec <= 3600):
        raise ValueError("timeout_sec harus 0<detik<=3600")
    if not isinstance(max_retries, int) or isinstance(max_retries, bool) \
            or not (0 <= max_retries <= 10):
        raise ValueError("max_retries harus bilangan 0-10")
    if idempotency_key is not None and (not isinstance(idempotency_key, str)
                                        or not idempotency_key
                                        or len(idempotency_key) > 128):
        raise ValueError("idempotency_key tidak valid")
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        if idempotency_key:
            existing = next((t for t in orch["tasks"]
                             if t.get("idempotency_key") == idempotency_key),
                            None)
            if existing is not None:
                return {"ok": True, "task": _public_task(existing),
                        "queued": existing.get("state") == "queued",
                        "promoted": [], "deduplicated": True,
                        "wip": {"active": len(_active_tasks(orch)),
                                "max": MAX_WIP},
                        "message": "Kunci idempotensi sudah dipakai; "
                                   "tugas lama dikembalikan, tidak "
                                   "digandakan."}
        worker = _find_worker(orch, worker_id)
        if worker is None:
            raise ValueError("worker tidak ditemukan")
        if worker.get("archived"):
            raise ValueError("worker terarsip tidak bisa menerima tugas")
        known = {t["id"] for t in orch["tasks"]}
        if parent_id and parent_id not in known:
            raise ValueError("parent task tidak ditemukan")
        missing = [d for d in depends_on if d not in known]
        if missing:
            raise ValueError("dependency tidak ditemukan: " + ", ".join(missing))
        kind = "qc" if "qc" in worker["role"].casefold() else "produksi"
        task = {"id": _id("t"), "worker_id": worker_id,
                "worker_name": worker["name"], "owner_id": worker_id,
                "owner_name": worker["name"], "parent_id": parent_id,
                "depends_on": depends_on, "task": task_text,
                "kind": kind, "status": "antre", "state": None,
                "version": 0, "app_version": APP_VERSION,
                "timeout_sec": timeout_sec, "retry_count": 0,
                "max_retries": max_retries,
                "idempotency_key": idempotency_key,
                "status_reason": None, "waiting_for": None,
                "transitions": [], "created_at": _now(),
                "started_at": None, "finished_at": None,
                "handoff": None, "qc": None}
        orch["tasks"].append(task)
        _set_state(task, "queued", "tugas dibuat Orchestrator untuk "
                                   "worker " + worker["name"])
        promoted = _promote_queue(orch)
        queued = task.get("state") == "queued"
        if queued and not task.get("waiting_for"):
            task["waiting_for"] = "WIP penuh; menunggu slot bebas (maks %d aktif)" % MAX_WIP
        worker.setdefault("messages", []).append({
            "role": "orchestrator", "at": _now(),
            "text": "Tugas dari Orchestrator (%s): %s" % (
                "antre: " + str(task.get("waiting_for")) if queued
                else "berjalan", task_text)})
        worker["messages"] = worker["messages"][-MAX_MESSAGES:]
        _refresh_worker_status(orch, worker)
        save_state(state)
        return {"ok": True, "task": _public_task(task), "queued": queued,
                "promoted": promoted, "deduplicated": False,
                "wip": {"active": len(_active_tasks(orch)), "max": MAX_WIP},
                "message": (("Tugas diantrekan: %s. Naik otomatis saat "
                             "syarat terpenuhi." % task.get("waiting_for"))
                            if queued else
                            "Tugas berjalan di worker %s." % worker["name"])}

def _fail_task(orch, task, reason):
    """Kegagalan/timeout: retry ke queued bila jatah ada, else failed."""
    task["retry_count"] = int(task.get("retry_count") or 0) + 1
    if task["retry_count"] <= int(task.get("max_retries") or 0):
        _set_state(task, "queued",
                   reason + "; retry %d/%d diantrekan"
                   % (task["retry_count"], task["max_retries"]))
        task["waiting_for"] = "retry diproses operator/orchestrator"
        return "queued"
    _set_state(task, "failed",
               reason + "; jatah retry habis (%d/%d)"
               % (task["retry_count"], task["max_retries"]))
    return "failed"


def process_task(task_id, processor):
    """Jalankan pemrosesan nyata untuk tugas running.

    Inferensi lokal maks 1 bersamaan: bila sibuk, tugas kembali queued
    dengan alasan transparan. Timeout/exception dicatat dan di-retry
    sesuai batas. Tanpa reviewer QC independen, handoff produksi
    menjadi blocked, bukan completed.
    """
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        task = _find_task(orch, task_id)
        if task is None:
            raise ValueError("tugas tidak ditemukan")
        if task.get("state") == "queued":
            raise ValueError("tugas masih antre (%s); belum bisa diproses"
                             % (task.get("waiting_for") or "WIP penuh"))
        if task.get("state") != "running":
            raise ValueError("tugas berstatus %s (%s), tidak bisa diproses"
                             % (task["status"], task.get("state")))
        if task_id in _INFERENCE_ACTIVE:
            raise ValueError("tugas sedang diproses pemanggil lain; "
                             "tunggu hasilnya, jangan proses ganda")
        _INFERENCE_ACTIVE[task_id] = _now()
        task_text, kind = task["task"], task["kind"]
        timeout_sec = float(task.get("timeout_sec") or DEFAULT_TIMEOUT_SEC)
    if not _INFERENCE_LOCK.acquire(blocking=False):
        with _LOCK:
            state = load_state()
            orch = _orch(state)
            task = _find_task(orch, task_id)
            if task is not None and task.get("state") == "running":
                _set_state(task, "queued",
                           "inferensi lokal sibuk (maks %d bersamaan); "
                           "tugas antre transparan" % MAX_INFERENCE)
                task["waiting_for"] = "inferensi lokal bebas"
                promoted = _promote_queue(orch)
                for w in orch["workers"]:
                    _refresh_worker_status(orch, w)
                save_state(state)
                _INFERENCE_ACTIVE.pop(task_id, None)
                return {"ok": True, "inference_queued": True,
                        "task": _public_task(task), "promoted": promoted,
                        "message": "Inferensi lokal sibuk (maks 1); tugas "
                                   "antre transparan, bukan diproses "
                                   "bersamaan."}
        _INFERENCE_ACTIVE.pop(task_id, None)
        raise ValueError("tugas tidak lagi running")
    started = time.monotonic()
    try:
        result = processor(task_text)
        error = None
    except Exception as e:  # dicatat sebagai kegagalan tugas, bukan 500
        result, error = None, "%s: %s" % (type(e).__name__, str(e)[:200])
    elapsed = time.monotonic() - started
    try:
        with _LOCK:
            state = load_state()
            orch = _orch(state)
            task = _find_task(orch, task_id)
            worker = _find_worker(orch, task["worker_id"])
            if error is not None or elapsed > timeout_sec:
                reason = ("timeout %.3f dtk melebihi batas %.3f dtk"
                          % (elapsed, timeout_sec)) if error is None \
                    else "pemrosesan gagal: " + error
                outcome = _fail_task(orch, task, reason)
                for t in orch["tasks"]:
                    if t.get("waiting_for") == "inferensi lokal bebas":
                        t["waiting_for"] = None
                promoted = _promote_queue(orch)
                for w in orch["workers"]:
                    _refresh_worker_status(orch, w)
                save_state(state)
                return {"ok": False, "task": _public_task(task),
                        "promoted": promoted, "error": reason,
                        "message": "Tugas %s: %s" % (outcome, reason)}
            meta = result.get("meta") or {}
            evidence = {
                "tier": meta.get("tier"), "verdict": meta.get("verdict"),
                "rule_id": meta.get("rule_id"), "tool": meta.get("tool"),
                "policy_decision": meta.get("policy_decision"),
                "jalur": meta.get("jalur"),
                "reasoning_status": meta.get("reasoning_status"),
                "plugins_active": meta.get("plugins_active"),
                "skills_active": meta.get("skills_active"),
                "app_version": APP_VERSION,
                "elapsed_sec": round(elapsed, 3),
                "source": "deterministik lokal RusaAi (routing + policy "
                          "nyata); bukan agent eksternal",
                "processed_at": _now(),
            }
            handoff = {
                "owner": task["worker_name"],
                "owner_id": task["worker_id"],
                "version": APP_VERSION, "evidence": evidence,
                "result": result.get("answer", ""),
                "label": "handoff worker lokal deterministik",
            }
            task["handoff"] = handoff
            if kind == "qc":
                _set_state(task, "completed",
                           "tugas QC selesai diproses")
                message = "Handoff selesai (tugas QC)."
            else:
                reviewers = [w for w in orch["workers"]
                             if not w.get("archived")
                             and "qc" in w["role"].casefold()
                             and w["id"] != task["worker_id"]]
                if reviewers:
                    _set_state(task, "review",
                               "handoff berbukti menunggu QC worker "
                               "terpisah")
                    task["waiting_for"] = "vonis QC dari " + ", ".join(
                        w["name"] for w in reviewers)
                    message = ("Handoff menunggu QC worker terpisah; "
                               "produsen tidak bisa meloloskan sendiri.")
                else:
                    _set_state(task, "blocked",
                               "tidak ada reviewer QC independen "
                               "tersedia; tugas blocked, bukan selesai")
                    task["waiting_for"] = "reviewer QC independen"
                    message = ("Handoff blocked: tidak ada reviewer QC "
                               "independen; buat/pulihkan worker "
                               "berperan qc terpisah dari produsen.")
            worker.setdefault("messages", []).append({
                "role": "worker", "at": _now(),
                "text": "Handoff (%s): %s\nBukti: tier %s, verdict %s, "
                        "rule %s, policy %s, versi aplikasi %s." % (
                            task["status"], handoff["result"][:600],
                            evidence["tier"], evidence["verdict"],
                            evidence["rule_id"],
                            evidence["policy_decision"], APP_VERSION)})
            worker["messages"] = worker["messages"][-MAX_MESSAGES:]
            for t in orch["tasks"]:
                if t.get("waiting_for") == "inferensi lokal bebas":
                    t["waiting_for"] = None
            promoted = _promote_queue(orch)
            for w in orch["workers"]:
                _refresh_worker_status(orch, w)
            save_state(state)
            return {"ok": True, "task": _public_task(task),
                    "promoted": promoted, "message": message}
    finally:
        _INFERENCE_ACTIVE.pop(task_id, None)
        _INFERENCE_LOCK.release()

def qc_review(task_id, qc_worker_id):
    """Vonis QC deterministik oleh worker QC terpisah dari produsen."""
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        task = _find_task(orch, task_id)
        if task is None:
            raise ValueError("tugas tidak ditemukan")
        qc_worker = _find_worker(orch, qc_worker_id)
        if qc_worker is None:
            raise ValueError("worker QC tidak ditemukan")
        if qc_worker.get("archived"):
            raise ValueError("worker QC terarsip tidak bisa menilai")
        if "qc" not in qc_worker["role"].casefold():
            raise ValueError("penilai harus worker berperan QC")
        if qc_worker_id == task["worker_id"]:
            raise ValueError("produsen tidak bisa meloloskan hasil sendiri; "
                             "QC harus worker terpisah")
        reviewable = task.get("state") == "review" or (
            task.get("state") == "blocked" and task.get("handoff")
            and task.get("waiting_for") == "reviewer QC independen")
        if not reviewable:
            raise ValueError("tugas berstatus %s (%s), tidak menunggu QC"
                             % (task["status"], task.get("state")))
        handoff = task.get("handoff") or {}
        evidence = handoff.get("evidence") or {}
        criteria = [
            {"name": "bukti handoff ada", "ok": bool(evidence)},
            {"name": "versi tercatat", "ok": bool(handoff.get("version"))},
            {"name": "pemilik tercatat dan bukan penilai",
             "ok": bool(handoff.get("owner")) and
             handoff.get("owner_id") != qc_worker_id},
            {"name": "tier dan verdict tercatat",
             "ok": bool(evidence.get("tier")) and
             bool(evidence.get("verdict"))},
            {"name": "verdict DIIZINKAN (bukan DITOLAK/perlu persetujuan)",
             "ok": evidence.get("verdict") == "DIIZINKAN"},
            {"name": "policy bukan DENY/REQUIRE_APPROVAL",
             "ok": evidence.get("policy_decision") not in
             ("DENY", "REQUIRE_APPROVAL", "PERLU PERSETUJUAN")},
            {"name": "hasil tidak kosong",
             "ok": bool((handoff.get("result") or "").strip())},
        ]
        passed = all(c["ok"] for c in criteria)
        failed = [c["name"] for c in criteria if not c["ok"]]
        task["qc"] = {
            "reviewer": qc_worker["name"], "reviewer_id": qc_worker_id,
            "verdict": "lolos" if passed else "revisi",
            "criteria": criteria,
            "reason": ("semua kriteria QC terpenuhi" if passed else
                       "gagal: " + "; ".join(failed)),
            "at": _now(), "version": APP_VERSION,
        }
        if passed:
            _set_state(task, "completed",
                       "QC terpisah %s: lolos, semua kriteria terpenuhi"
                       % qc_worker["name"])
        else:
            _set_state(task, "blocked",
                       "QC terpisah %s: revisi — %s"
                       % (qc_worker["name"], task["qc"]["reason"]),
                       legacy="revisi")
            task["waiting_for"] = "perbaikan produsen lalu retry"
        producer = _find_worker(orch, task["worker_id"])
        for target, text in (
                (qc_worker, "Vonis QC untuk tugas %s (%s): %s — %s."
                 % (task["id"], task["worker_name"],
                    task["qc"]["verdict"].upper(), task["qc"]["reason"])),
                (producer, "Hasil QC dari %s: %s — %s."
                 % (qc_worker["name"], task["qc"]["verdict"].upper(),
                    task["qc"]["reason"]))):
            if target is not None:
                target.setdefault("messages", []).append(
                    {"role": "qc", "at": _now(), "text": text})
                target["messages"] = target["messages"][-MAX_MESSAGES:]
        for w in orch["workers"]:
            _refresh_worker_status(orch, w)
        save_state(state)
        return {"ok": True, "task": _public_task(task),
                "verdict": task["qc"]["verdict"],
                "criteria": criteria, "reason": task["qc"]["reason"]}


def complete_task(task_id):
    """Completed hanya bila handoff berbukti + QC lolos bila produksi."""
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        task = _find_task(orch, task_id)
        if task is None:
            raise ValueError("tugas tidak ditemukan")
        if task.get("state") == "completed":
            return {"ok": True, "task": _public_task(task)}
        handoff = task.get("handoff") or {}
        if not handoff.get("evidence") or not handoff.get("version") \
                or not handoff.get("owner"):
            raise ValueError("handoff tanpa bukti/versi/pemilik tidak bisa "
                             "ditandai selesai")
        if task.get("state") == "blocked":
            raise ValueError("tugas blocked (%s); menunggu %s, bukan "
                             "selesai" % (task.get("status_reason"),
                                          task.get("waiting_for")))
        if task["kind"] == "produksi" and \
                (task.get("qc") or {}).get("verdict") != "lolos":
            raise ValueError("tugas produksi belum lolos QC worker "
                             "terpisah; belum bisa ditandai selesai")
        _set_state(task, "completed", "handoff berbukti lengkap"
                   + (" dan QC lolos" if task["kind"] == "produksi" else ""))
        promoted = _promote_queue(orch)
        worker = _find_worker(orch, task["worker_id"])
        if worker is not None:
            _refresh_worker_status(orch, worker)
        save_state(state)
        return {"ok": True, "task": _public_task(task),
                "promoted": promoted}


def retry_task(task_id, reason="retry manual operator"):
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        task = _find_task(orch, task_id)
        if task is None:
            raise ValueError("tugas tidak ditemukan")
        if task.get("state") not in ("failed", "blocked"):
            raise ValueError("hanya tugas failed/blocked yang bisa retry; "
                             "status sekarang %s" % task.get("state"))
        if int(task.get("retry_count") or 0) >= int(task.get("max_retries") or 0):
            raise ValueError("jatah retry habis (%d/%d)"
                             % (task["retry_count"], task["max_retries"]))
        task["retry_count"] = int(task.get("retry_count") or 0) + 1
        task["handoff"] = None
        task["qc"] = None
        _set_state(task, "queued", "%s; retry %d/%d"
                   % (reason, task["retry_count"], task["max_retries"]))
        promoted = _promote_queue(orch)
        if task.get("state") == "queued" and not task.get("waiting_for"):
            task["waiting_for"] = "WIP penuh; menunggu slot bebas"
        for w in orch["workers"]:
            _refresh_worker_status(orch, w)
        save_state(state)
        return {"ok": True, "task": _public_task(task),
                "promoted": promoted}


def cancel_task(task_id, reason="dibatalkan operator"):
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        task = _find_task(orch, task_id)
        if task is None:
            raise ValueError("tugas tidak ditemukan")
        _set_state(task, "canceled", reason)
        promoted = _promote_queue(orch)
        for w in orch["workers"]:
            _refresh_worker_status(orch, w)
        save_state(state)
        return {"ok": True, "task": _public_task(task),
                "promoted": promoted}


def transition_task(task_id, to_state, reason=""):
    """Transisi manual tervalidasi; completed tetap lewat gerbang QC."""
    reason = (reason or "").strip()[:300] or "transisi manual operator"
    if to_state not in TASK_STATES:
        raise ValueError("state tujuan tidak valid")
    if to_state == "completed":
        return complete_task(task_id)
    if to_state == "canceled":
        return cancel_task(task_id, reason)
    if to_state == "queued":
        return retry_task(task_id, reason)
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        task = _find_task(orch, task_id)
        if task is None:
            raise ValueError("tugas tidak ditemukan")
        if to_state == "running":
            if len(_active_tasks(orch)) >= MAX_WIP:
                raise ValueError("WIP penuh; tugas tetap queued")
            if not _deps_completed(orch, task):
                raise ValueError("dependency belum completed")
        if to_state == "review" and not task.get("handoff"):
            raise ValueError("review butuh handoff berbukti dulu")
        _set_state(task, to_state, reason)
        if to_state == "blocked":
            task["waiting_for"] = "keputusan operator"
        promoted = _promote_queue(orch)
        for w in orch["workers"]:
            _refresh_worker_status(orch, w)
        save_state(state)
        return {"ok": True, "task": _public_task(task),
                "promoted": promoted}


def rename_worker(worker_id, name):
    name = (name or "").strip()
    if not name or len(name) > 64:
        raise ValueError("nama worker wajib, maks 64 karakter")
    with _LOCK:
        state = load_state()
        orch = _orch(state)
        worker = _find_worker(orch, worker_id)
        if worker is None:
            raise ValueError("worker tidak ditemukan")
        if any(w["id"] != worker_id and not w.get("archived")
               and w["name"].casefold() == name.casefold()
               for w in orch["workers"]):
            raise ValueError("nama worker aktif sudah dipakai: %s" % name)
        worker["name"] = name
        save_state(state)
        return {"ok": True, "worker": _public_worker(orch, worker)}
