"""Mesin jadwal pengerjaan lokal RusaAi (v1.5.0).

Target jadwal: orchestrator, worker, atau agent proyek langsung
(target_type="agent_proyek" + project_id + agent_id; eksekusi lewat
projects.assign_agent, bukan lewat chat, isolasi sumber agent tetap).
Jadwal hanya berjalan saat aplikasi/backend lokal hidup; tidak ada
klaim berjalan saat PC mati. Jadwal bersifat AUTONOMUS: saat waktunya tiba RusaAi sendiri
memulai tugas ke worker/orchestrator tanpa klik user, memantau
sampai selesai/gagal/terblokir, dan melaporkan hasil ke chat
orchestrator (laporan backend yang diambil UI) + riwayat berbukti.
Gagal dicoba ulang maks 2x dengan backoff 30 lalu 120 detik,
sesudah itu FAIL tercatat. Slot terlewat saat backend mati:
catch-up SEKALI untuk slot terlewat terbaru saja saat hidup lagi
(tidak menumpuk semua slot), tercatat sebagai catch-up, idempoten.
Tugas terjadwal berbau biaya/publish/komunikasi eksternal/
penghapusan permanen BERHENTI blocked menunggu persetujuan user,
tidak dieksekusi autonomus.

Saat waktunya tiba, tugas worker masuk task engine (assign +
process) sehingga WIP <=3 dan inferensi maks 1 tetap dihormati;
antre karena WIP/inferensi dicatat BLOCKED beralasan dengan task ID.
Idempotensi per jadwal+slot waktu: restart/tick ganda tidak
menggandakan eksekusi slot yang sama. Zona waktu Asia/Jakarta
(UTC+7, tanpa DST) untuk perhitungan harian/mingguan.
"""
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from . import __version__ as APP_VERSION
from .features import load_state, save_state
from . import workers as workers_mod

JAKARTA = timezone(timedelta(hours=7), "Asia/Jakarta")
GRACE_SEC = 120
RETRY_BACKOFF_SEC = (30, 120)
MAX_SCHEDULE_RETRIES = 2
APPROVAL_KEYWORDS = (
    "publish", "posting", "upload publik", "kirim email",
    "kirim whatsapp", "kirim pesan ke", "bayar", "pembayaran",
    "beli ", "checkout", "iklan berbayar", "hapus permanen",
    "delete permanen", "transfer uang", "top up", "top-up")
PATTERNS = ("sekali", "harian", "mingguan")
REASONING = ("lokal", "standar", "lebih_besar")
_LOCK = threading.Lock()


def _now():
    return int(time.time())


def _id(prefix):
    return prefix + uuid.uuid4().hex[:10]


def compute_next(start_at, pattern, after):
    """Slot berikutnya > after untuk pola harian/mingguan (Jakarta).

    start_at/after epoch detik. Pola sekali mengembalikan start_at.
    """
    if pattern == "sekali":
        return int(start_at)
    step = timedelta(days=1 if pattern == "harian" else 7)
    cand = datetime.fromtimestamp(int(start_at), JAKARTA)
    limit = datetime.fromtimestamp(int(after), JAKARTA)
    while cand <= limit:
        cand += step
    return int(cand.timestamp())


def _schedules(state):
    state.setdefault("schedules", [])
    state.setdefault("schedule_runs", [])
    state.setdefault("orchestrator_reports", [])
    return state["schedules"], state["schedule_runs"]


def _find(state, schedule_id):
    schedules, _ = _schedules(state)
    return next((s for s in schedules if s["id"] == schedule_id), None)


def _validate(data, partial=False):
    out = {}
    if not partial or "name" in data:
        name = (data.get("name") or "").strip()
        if not name or len(name) > 120:
            raise ValueError("nama jadwal wajib, maks 120 karakter")
        out["name"] = name
    if not partial or "task" in data:
        task = (data.get("task") or "").strip()
        if not task or len(task) > 2000:
            raise ValueError("tugas/perintah wajib, maks 2000 karakter")
        out["task"] = task
    if not partial or "worker_id" in data:
        wid = data.get("worker_id") or "orchestrator"
        if not isinstance(wid, str) or len(wid) > 64:
            raise ValueError("worker_id tidak valid")
        out["worker_id"] = wid
    if not partial or "start_at" in data:
        start = data.get("start_at")
        if not isinstance(start, (int, float)) or isinstance(start, bool) \
                or start != start or start in (float("inf"), float("-inf")) \
                or not (946684800 <= start <= 4102444800):
            raise ValueError("start_at wajib epoch detik wajar "
                             "(2000-2100)")
        out["start_at"] = int(start)
    if not partial or "pattern" in data:
        pattern = data.get("pattern") or "sekali"
        if pattern not in PATTERNS:
            raise ValueError("pola harus sekali/harian/mingguan")
        out["pattern"] = pattern
    if not partial or "reasoning_level" in data:
        level = data.get("reasoning_level") or "lokal"
        if level not in REASONING:
            raise ValueError("reasoning_level tidak valid")
        out["reasoning_level"] = level
    if not partial or "target_type" in data or "project_id" in data \
            or "agent_id" in data:
        ttype = data.get("target_type") or (
            "agent_proyek" if data.get("agent_id") else
            "orchestrator" if (data.get("worker_id") or "orchestrator")
            == "orchestrator" else "worker")
        if ttype not in ("orchestrator", "worker", "agent_proyek"):
            raise ValueError("target_type harus orchestrator/worker/agent_proyek")
        out["target_type"] = ttype
        for key in ("project_id", "agent_id"):
            val = data.get(key)
            if val is not None and (not isinstance(val, str) or len(val) > 64):
                raise ValueError(key + " tidak valid")
            out[key] = val or None
        if ttype == "agent_proyek" and not (out["project_id"]
                                            and out["agent_id"]):
            raise ValueError("jadwal agent proyek wajib project_id + agent_id")
        if ttype != "agent_proyek":
            out["project_id"] = out["agent_id"] = None
    if "enabled" in data:
        if not isinstance(data["enabled"], bool):
            raise ValueError("enabled wajib boolean")
        out["enabled"] = data["enabled"]
    return out


def _next_for(schedule, now):
    if schedule["pattern"] == "sekali":
        return schedule["start_at"]
    if schedule["start_at"] > now:
        return schedule["start_at"]
    return compute_next(schedule["start_at"], schedule["pattern"], now)


def _public(schedule):
    out = dict(schedule)
    out["timezone"] = "Asia/Jakarta"
    out["next_run_jakarta"] = (
        datetime.fromtimestamp(schedule["next_run_at"], JAKARTA)
        .strftime("%Y-%m-%d %H:%M:%S") + " WIB"
        if schedule.get("next_run_at") else None)
    return out


def schedules_payload():
    with _LOCK:
        state = load_state()
        schedules, runs = _schedules(state)
        return {"ok": True, "timezone": "Asia/Jakarta",
                "note": "Jadwal AUTONOMUS hanya saat aplikasi/backend "
                        "lokal hidup: RusaAi memulai, memantau, dan "
                        "melaporkan hasil sendiri. Terlewat saat mati: "
                        "catch-up sekali slot terbaru. Tugas biaya/"
                        "publish/eksternal/hapus permanen berhenti "
                        "menunggu persetujuan user.",
                "schedules": [_public(s) for s in schedules],
                "runs": runs[-50:],
                "reports": state.get("orchestrator_reports", [])[-50:]}


def _resolve_agent_target(state, fields):
    """Validasi agent proyek ada; kembalikan label target jujur."""
    if fields.get("target_type") != "agent_proyek":
        return "Orchestrator" if fields.get("target_type") == "orchestrator" \
            else "Worker " + str(fields.get("worker_id"))
    project = next((x for x in state.get("projects") or []
                    if x.get("id") == fields.get("project_id")), None)
    if project is None:
        raise ValueError("proyek target jadwal tidak ditemukan")
    agent = next((x for x in project.get("agents") or []
                  if x.get("id") == fields.get("agent_id")), None)
    if agent is None:
        raise ValueError("agent proyek target jadwal tidak ditemukan "
                         "di proyek itu (isolasi antarproyek)")
    return "Agent proyek %s (%s)" % (agent["name"], project["name"])


def create_schedule(data, now=None):
    now = _now() if now is None else int(now)
    fields = _validate(data)
    with _LOCK:
        state = load_state()
        schedules, _ = _schedules(state)
        fields["target_label"] = _resolve_agent_target(state, fields)
        schedule = {"id": _id("j"), **fields,
                    "enabled": fields.get("enabled", True),
                    "created_at": now, "last_run_at": None,
                    "last_result": None}
        schedule["next_run_at"] = _next_for(schedule, now)
        schedules.append(schedule)
        save_state(state)
        return {"ok": True, "schedule": _public(schedule)}


def update_schedule(schedule_id, data, now=None):
    now = _now() if now is None else int(now)
    fields = _validate(data, partial=True)
    with _LOCK:
        state = load_state()
        schedule = _find(state, schedule_id)
        if schedule is None:
            raise ValueError("jadwal tidak ditemukan")
        merged = {**schedule, **fields}
        fields["target_label"] = _resolve_agent_target(state, merged)
        schedule.update(fields)
        schedule["next_run_at"] = _next_for(schedule, now)
        save_state(state)
        return {"ok": True, "schedule": _public(schedule)}


def delete_schedule(schedule_id):
    with _LOCK:
        state = load_state()
        schedules, _ = _schedules(state)
        if _find(state, schedule_id) is None:
            raise ValueError("jadwal tidak ditemukan")
        state["schedules"] = [s for s in schedules
                              if s["id"] != schedule_id]
        save_state(state)
        return {"ok": True, "deleted": schedule_id}


def _record_run(state, schedule, slot_at, status, reason, evidence=None,
                task_id=None, attempt=0, final=True):
    _, runs = _schedules(state)
    run = {"id": _id("r"), "schedule_id": schedule["id"],
           "schedule_name": schedule["name"], "slot_at": int(slot_at),
           "slot_jakarta": datetime.fromtimestamp(int(slot_at), JAKARTA)
           .strftime("%Y-%m-%d %H:%M:%S") + " WIB",
           "started_at": _now(), "finished_at": _now(),
           "status": status, "reason": reason, "evidence": evidence,
           "task_id": task_id, "attempt": attempt, "final": final,
           "app_version": APP_VERSION}
    runs.append(run)
    state["schedule_runs"] = runs[-200:]
    schedule["last_run_at"] = int(slot_at)
    schedule["last_result"] = {"status": status, "reason": reason,
                               "at": run["finished_at"],
                               "task_id": task_id, "attempt": attempt}
    if final:
        state.setdefault("orchestrator_reports", []).append({
            "id": run["id"], "at": run["finished_at"],
            "text": "Jadwal autonomus '%s' slot %s: %s — %s" % (
                schedule["name"], run["slot_jakarta"], status, reason)})
        state["orchestrator_reports"] = \
            state["orchestrator_reports"][-100:]
    return run


def _advance(schedule, slot_at):
    if schedule["pattern"] == "sekali":
        schedule["enabled"] = False
        schedule["next_run_at"] = None
    else:
        schedule["next_run_at"] = compute_next(
            schedule["start_at"], schedule["pattern"], slot_at)


def _execute(schedule, slot_at, processor_factory, manual=False, attempt=0, catchup=False, now=None):
    """Eksekusi satu slot; idempoten per jadwal+slot (kecuali manual)."""
    slot_key = "%s:%d" % (schedule["id"], int(slot_at))
    with _LOCK:
        state = load_state()
        _, runs = _schedules(state)
        if not manual and attempt == 0 and any(
                r["schedule_id"] == schedule["id"]
                and r["slot_at"] == int(slot_at) and r.get("final", True)
                for r in runs):
            return {"ok": True, "deduplicated": True,
                    "message": "slot sudah dieksekusi; tidak digandakan"}
        current = _find(state, schedule["id"])
        if current is None:
            raise ValueError("jadwal tidak ditemukan")
        schedule = dict(current)
    status, reason, evidence, task_id = "FAIL", "", None, None
    lowered = schedule["task"].casefold()
    hit = next((k for k in APPROVAL_KEYWORDS if k in lowered), None)
    if hit:
        with _LOCK:
            state = load_state()
            current = _find(state, schedule["id"])
            run = _record_run(
                state, current, slot_at, "BLOCKED",
                "menunggu persetujuan user: tugas terjadwal menyentuh "
                "'%s' (biaya/publish/komunikasi eksternal/penghapusan "
                "permanen tidak dieksekusi autonomus)" % hit.strip(),
                {"approval_keyword": hit.strip()}, None, attempt)
            if not manual:
                _advance(current, slot_at)
            save_state(state)
            return {"ok": False, "run": run, "schedule": _public(current)}
    processor = processor_factory(schedule["reasoning_level"])
    try:
        if schedule.get("target_type") == "agent_proyek":
            from . import projects as projects_mod
            result = projects_mod.assign_agent(
                schedule["project_id"], schedule["agent_id"],
                schedule["task"],
                idempotency_key="jadwal:" + slot_key +
                (":manual:" + uuid.uuid4().hex[:8] if manual else ""))
            handoff = result.get("handoff") or {}
            evidence = {"target_type": "agent_proyek",
                        "project_id": schedule["project_id"],
                        "agent_id": schedule["agent_id"],
                        "target_label": schedule.get("target_label"),
                        "agent_status": result.get("status"),
                        "deduplicated": bool(result.get("deduplicated")),
                        "sources": [e.get("citation") or e.get("source")
                                    for e in handoff.get("evidence") or []],
                        "qc": handoff.get("qc"),
                        "source": "agent proyek langsung (bukan chat)"}
            if result.get("ok"):
                status = "PASS"
                reason = ("dijalankan agent proyek langsung; hasil "
                          "menunggu QC terpisah")
            elif result.get("status") in (
                    "BLOCKED_MENUNGGU_PERSETUJUAN", "DITOLAK_NONAKTIF"):
                status = "BLOCKED"
                reason = result.get("detail") or result["status"]
            else:
                status = "FAIL"
                reason = result.get("detail") or "agent proyek gagal"
        elif schedule["worker_id"] == "orchestrator":
            result = processor(schedule["task"])
            meta = result.get("meta") or {}
            evidence = {"tier": meta.get("tier"),
                        "verdict": meta.get("verdict"),
                        "rule_id": meta.get("rule_id"),
                        "jalur": meta.get("jalur"),
                        "source": "orchestrator lokal deterministik"}
            status = ("FAIL" if meta.get("verdict") == "DITOLAK"
                      else "BLOCKED" if meta.get("verdict")
                      == "PERLU PERSETUJUAN" else "PASS")
            reason = "dijalankan orchestrator lokal"
        else:
            assigned = workers_mod.assign_task(
                schedule["worker_id"], schedule["task"],
                idempotency_key="jadwal:" + slot_key +
                (":manual:" + uuid.uuid4().hex[:8] if manual else ""))
            task_id = assigned["task"]["id"]
            if assigned["queued"]:
                status = "BLOCKED"
                reason = ("antre task engine: " +
                          str(assigned["task"].get("waiting_for")))
                evidence = {"task_state": assigned["task"]["state"]}
            else:
                processed = workers_mod.process_task(task_id, processor)
                task = processed["task"]
                evidence = (task.get("handoff") or {}).get("evidence")
                if processed.get("inference_queued"):
                    status, reason = "BLOCKED", processed["message"]
                elif not processed.get("ok"):
                    status = "FAIL"
                    reason = processed.get("error") or "pemrosesan gagal"
                elif task["state"] in ("review", "completed"):
                    status = "PASS"
                    reason = processed["message"]
                elif task["state"] == "blocked":
                    status, reason = "BLOCKED", processed["message"]
                else:
                    status, reason = "FAIL", processed["message"]
    except Exception as e:
        status = "FAIL"
        reason = "%s: %s" % (type(e).__name__, str(e)[:200])
    with _LOCK:
        state = load_state()
        current = _find(state, schedule["id"])
        if current is None:
            raise ValueError("jadwal tidak ditemukan")
        if catchup:
            reason = "catch-up slot terlewat terbaru: " + reason
        will_retry = (status == "FAIL" and not manual
                      and attempt < MAX_SCHEDULE_RETRIES)
        if will_retry:
            backoff = RETRY_BACKOFF_SEC[attempt]
            reason += ("; retry %d/%d dalam %d detik"
                       % (attempt + 1, MAX_SCHEDULE_RETRIES, backoff))
            current["pending_retry"] = {
                "slot_at": int(slot_at), "attempt": attempt + 1,
                "next_at": (now or _now()) + backoff, "backoff_sec": backoff}
        else:
            current.pop("pending_retry", None)
        run = _record_run(state, current, slot_at, status, reason,
                          evidence, task_id, attempt,
                          final=not will_retry)
        if not manual and not will_retry:
            _advance(current, slot_at)
        save_state(state)
        return {"ok": status == "PASS", "run": run,
                "schedule": _public(current)}


def run_now(schedule_id, processor_factory, now=None):
    now = _now() if now is None else int(now)
    with _LOCK:
        state = load_state()
        schedule = _find(state, schedule_id)
        if schedule is None:
            raise ValueError("jadwal tidak ditemukan")
        snapshot = dict(schedule)
    return _execute(snapshot, now, processor_factory, manual=True)


def tick_schedules(processor_factory, now=None):
    """Tick autonomus: retry jatuh tempo, slot tiba, catch-up sekali."""
    now = _now() if now is None else int(now)
    results = []
    with _LOCK:
        state = load_state()
        schedules, _ = _schedules(state)
        retries = [dict(s) for s in schedules if s.get("enabled")
                   and (s.get("pending_retry") or {}).get("next_at", 0)
                   and s["pending_retry"]["next_at"] <= now]
        due = [dict(s) for s in schedules
               if s.get("enabled") and s.get("next_run_at")
               and s["next_run_at"] <= now
               and not s.get("pending_retry")]
    for schedule in retries:
        pending = schedule["pending_retry"]
        results.append(_execute(schedule, pending["slot_at"],
                                processor_factory,
                                attempt=pending["attempt"], now=now))
    for schedule in due:
        slot = schedule["next_run_at"]
        if now - slot > GRACE_SEC:
            # Catch-up sekali: slot terlewat TERBARU saja.
            latest = slot
            if schedule["pattern"] != "sekali":
                while True:
                    nxt = compute_next(schedule["start_at"],
                                       schedule["pattern"], latest)
                    if nxt > now:
                        break
                    latest = nxt
            results.append(_execute(schedule, latest, processor_factory,
                                    catchup=True, now=now))
        else:
            results.append(_execute(schedule, slot, processor_factory, now=now))
    return results

def start_scheduler(processor_factory, interval=5):
    def loop():
        while True:
            try:
                tick_schedules(processor_factory)
            except Exception:
                pass  # tick berikutnya mencoba lagi; riwayat mencatat gagal
            time.sleep(interval)
    thread = threading.Thread(target=loop, daemon=True,
                              name="rusaai-scheduler")
    thread.start()
    return thread
