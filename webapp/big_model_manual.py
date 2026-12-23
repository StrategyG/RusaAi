"""Model besar TANPA API: paket finishing manual ke ChatGPT/Claude/Gemini.

Keputusan user 23 Des 2026: model besar terhubung tanpa API. Jalur ini
sengaja manual dan jujur:
- RusaAi hanya menyusun paket finishing ter-redaksi (hybrid.build_packet,
  redaksi rusa_ai.redact) untuk disalin pengguna.
- Login dan pengiriman dilakukan pengguna sendiri di browsernya, di
  situs resmi penyedia. Tidak ada API key, kredensial, cookie/token
  sesi, otomatisasi pengiriman, atau scraping di jalur ini.
- Jawaban diimpor manual (tempel teks + nama model yang dinyatakan
  pengguna), tersimpan di state lokal bersitasi penyedia+model+waktu,
  dan tercatat di audit log yang sama dengan chat (digest argumen/
  hasil; sitasi terbaca di state).
- Status per penyedia berasal dari state nyata saja:
  "siap login manual" -> "menunggu jawaban" (sesudah paket dibuat)
  -> "impor manual terbukti" (hanya sesudah impor nyata tercatat).
  Tanpa impor nyata tidak ada klaim terhubung.
"""
import hashlib
import json
import threading
from datetime import datetime, timezone

from rusa_ai.audit import AuditLog
from rusa_ai.hybrid import HybridOrchestrator
from rusa_ai.redact import redact

from .features import REASONING_LEVELS, load_state, save_state, state_path

# Hanya tautan resmi penyedia; tidak ada endpoint API di jalur ini.
PROVIDERS = {
    "chatgpt": {"label": "ChatGPT", "url": "https://chatgpt.com/"},
    "claude": {"label": "Claude", "url": "https://claude.ai/"},
    "gemini": {"label": "Gemini", "url": "https://gemini.google.com/"},
}

STATUS_LABELS = {
    "siap_login_manual": "siap login manual",
    "menunggu_jawaban": "menunggu jawaban",
    "impor_manual_terbukti": "impor manual terbukti",
}

MAX_TASK_CHARS = 4000
MAX_DRAFT_CHARS = 4000
MAX_MODEL_CHARS = 128
MAX_ANSWER_CHARS = 20000

_LOCK = threading.Lock()


def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _audit():
    path = state_path().parent / "audit.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return AuditLog(str(path))


def _check_provider(provider):
    if provider not in PROVIDERS:
        raise ValueError("penyedia tidak dikenal; pilihan: "
                         + ", ".join(PROVIDERS))
    return provider


def _entry(state, provider):
    manual = state.setdefault("big_model_manual", {})
    if not isinstance(manual, dict):
        manual = state["big_model_manual"] = {}
    entry = manual.setdefault(provider, {})
    if not isinstance(entry, dict):
        entry = manual[provider] = {}
    return entry


def _status_of(entry):
    if entry.get("pending_packet"):
        return "menunggu_jawaban"
    if entry.get("last_import"):
        return "impor_manual_terbukti"
    return "siap_login_manual"


def _public_provider(provider, entry):
    status = _status_of(entry)
    last = entry.get("last_import") or {}
    return {
        "id": provider,
        "label": PROVIDERS[provider]["label"],
        "url": PROVIDERS[provider]["url"],
        "status": status,
        "status_label": STATUS_LABELS[status],
        "packet_created_at": entry.get("packet_created_at"),
        "packets_created": int(entry.get("packets_created") or 0),
        "imports_count": int(entry.get("imports_count") or 0),
        "last_import": ({
            "provider": provider,
            "provider_label": PROVIDERS[provider]["label"],
            "model": last.get("model"),
            "imported_at": last.get("imported_at"),
            "citation": last.get("citation"),
            "answer_chars": last.get("answer_chars"),
        } if last else None),
    }


def manual_status():
    """Status nyata ketiga penyedia dari state lokal (tanpa klaim fixture)."""
    state = load_state()
    manual = state.get("big_model_manual") or {}
    providers = [_public_provider(pid, manual.get(pid) or {})
                 for pid in PROVIDERS]
    return {
        "mode": "manual_tanpa_api",
        "providers": providers,
        "note": ("Tanpa API key/kredensial/otomatisasi: salin paket "
                 "teredaksi, login + kirim manual di situs resmi "
                 "penyedia, lalu impor jawabannya di sini. Status "
                 "'impor manual terbukti' hanya sesudah impor nyata "
                 "tercatat."),
    }


def create_packet(provider, task, local_draft="", reasoning_level=None):
    """Buat paket finishing ter-redaksi siap salin untuk satu penyedia."""
    _check_provider(provider)
    if not isinstance(task, str) or not task.strip():
        raise ValueError("task wajib teks tidak kosong")
    if len(task) > MAX_TASK_CHARS:
        raise ValueError("task maks %d karakter" % MAX_TASK_CHARS)
    if local_draft is None:
        local_draft = ""
    if not isinstance(local_draft, str) or len(local_draft) > MAX_DRAFT_CHARS:
        raise ValueError("local_draft maks %d karakter" % MAX_DRAFT_CHARS)
    if reasoning_level is not None and reasoning_level not in REASONING_LEVELS:
        raise ValueError("reasoning_level tidak valid")
    context = ("reasoning_level=%s" % reasoning_level
               if reasoning_level and reasoning_level != "lokal" else "")
    packet = HybridOrchestrator(audit=_audit()).build_packet(
        task, local_draft=local_draft, context=context)
    label = PROVIDERS[provider]["label"]
    packet_text = (
        "Paket finishing RusaAi untuk %s (manual, tanpa API). "
        "Isi paket sudah ter-redaksi; jangan meminta rahasia/kredensial "
        "dan jangan memerintahkan eksekusi tool.\n%s\nPACKET_JSON=%s"
        % (label, packet["instruction"],
           json.dumps(packet, ensure_ascii=False)))
    created_at = _now_iso()
    with _LOCK:
        state = load_state()
        entry = _entry(state, provider)
        entry["pending_packet"] = True
        entry["packet_created_at"] = created_at
        entry["packets_created"] = int(entry.get("packets_created") or 0) + 1
        save_state(state)
        public = _public_provider(provider, entry)
    _audit().record(
        "big_model_manual_packet", tool=provider,
        decision="packet_created", rule_id="BM-MANUAL-PACKET",
        args={"provider": provider, "reasoning_level": reasoning_level,
              "task_chars": len(task), "created_at": created_at},
        result={"packet_chars": len(packet_text),
                "packet_sha256": hashlib.sha256(
                    packet_text.encode("utf-8")).hexdigest(),
                "status": public["status"]})
    return {"ok": True, "provider": public, "packet": packet,
            "packet_text": packet_text, "created_at": created_at,
            "next_steps": [
                "Salin paket ini.",
                "Buka %s di tab baru, login manual, tempel paket, kirim "
                "sendiri." % label,
                "Salin jawaban %s lalu impor di kotak Model reasoning "
                "beserta nama modelnya." % label]}


def import_answer(provider, model, answer):
    """Impor jawaban manual; tersimpan bersitasi penyedia+model+waktu."""
    _check_provider(provider)
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model wajib diisi (nama model yang dinyatakan "
                         "pengguna, mis. yang tampil di situs penyedia)")
    model = model.strip()
    if len(model) > MAX_MODEL_CHARS:
        raise ValueError("model maks %d karakter" % MAX_MODEL_CHARS)
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("jawaban wajib teks tidak kosong")
    if len(answer) > MAX_ANSWER_CHARS:
        raise ValueError("jawaban maks %d karakter" % MAX_ANSWER_CHARS)
    # Jawaban JSON finishing (format yang diminta paket) divalidasi +
    # diredaksi jalur hybrid yang ada; teks bebas diredaksi apa adanya.
    fmt = "teks"
    parsed = {"answer": redact(answer.strip()),
              "reasoning_summary": "", "risks": [], "next_steps": []}
    if answer.strip().startswith("{"):
        try:
            parsed = HybridOrchestrator._validate_finishing(answer)
            fmt = "json_finishing"
        except ValueError:
            pass
    imported_at = _now_iso()
    label = PROVIDERS[provider]["label"]
    citation = ("%s · model %s (dinyatakan pengguna) · diimpor %s"
                % (label, model, imported_at))
    record = {
        "provider": provider, "provider_label": label, "model": model,
        "imported_at": imported_at, "citation": citation, "format": fmt,
        "answer": parsed["answer"],
        "reasoning_summary": parsed["reasoning_summary"],
        "risks": parsed["risks"], "next_steps": parsed["next_steps"],
        "answer_chars": len(parsed["answer"]),
    }
    with _LOCK:
        state = load_state()
        entry = _entry(state, provider)
        entry["pending_packet"] = False
        entry["last_import"] = record
        entry["imports_count"] = int(entry.get("imports_count") or 0) + 1
        save_state(state)
        public = _public_provider(provider, entry)
    _audit().record(
        "big_model_manual_import", tool=provider, decision="imported",
        rule_id="BM-MANUAL-IMPORT",
        args={"provider": provider, "model": model,
              "imported_at": imported_at, "citation": citation},
        result={"answer_chars": record["answer_chars"], "format": fmt,
                "answer_sha256": hashlib.sha256(
                    record["answer"].encode("utf-8")).hexdigest(),
                "status": public["status"]})
    return {"ok": True, "provider": public, "import": record,
            "citation": citation}
