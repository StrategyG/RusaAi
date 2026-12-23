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

Validasi sitasi impor (23 Des 2026, pendapat kedua ChatGPT):
- Paket membawa task_id selalu; project_id opsional. Bila project_id
  diberikan, paket konteks memuat context_version proyek + daftar
  sumber (source_id + halaman tersedia) dan instruksi format sitasi
  kanonis "[src-..., halaman N]".
- Impor memparsing sitasi source_id+halaman dari jawaban lalu
  memvalidasinya ke indeks proyek yang sama (proyek paket, atau
  project_id eksplisit bila tidak ada paket menunggu). Sitasi hanya
  "terverifikasi" bila source_id ada di proyek itu DAN halamannya
  termasuk halaman tersedia. Selain itu "tidak_terverifikasi" dengan
  alasan: halaman_salah / id_tidak_ada / proyek_lain / tanpa_sitasi
  (plus konteks/task tidak cocok). Status keseluruhan terverifikasi
  hanya bila ada sitasi dan SEMUANYA terverifikasi; tidak pernah
  dilabeli terverifikasi di luar syarat itu. "impor manual terbukti"
  hanya soal impor tercatat, BUKAN bukti sitasi benar.
"""
import hashlib
import json
import re
import secrets
import threading
from datetime import datetime, timezone

from rusa_ai.audit import AuditLog
from rusa_ai.hybrid import HybridOrchestrator
from rusa_ai.redact import redact

from . import projects as projects_mod
from .claim_support import score_claim_support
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

CITATION_FORMAT = "[src-..., halaman N]"
MAX_TASK_CHARS = 4000
MAX_DRAFT_CHARS = 4000
MAX_MODEL_CHARS = 128
MAX_ANSWER_CHARS = 20000
MAX_PACKET_SOURCES = 100
MAX_CITATIONS = 50

_LOCK = threading.Lock()

_SRC_ID = r"src-[A-Za-z0-9][A-Za-z0-9_-]*"
# Kanonis [src-..., halaman N] + varian wajar yang tetap tegas ID+halaman.
_CITATION_RES = (
    re.compile(r"\[\s*(%s)\s*,\s*halaman\s+(\d+)\s*\]" % _SRC_ID, re.I),
    re.compile(r"\[\s*(%s)\s+(?:halaman|page|p\.)\s*(\d+)\s*\]" % _SRC_ID,
               re.I),
    re.compile(r"(?:source_id|sumber_id)\s*[:=]\s*\"?(%s)\"?[^\n\]]{0,40}?"
               r"(?:halaman|page|p\.)\s*[:=]?\s*(\d+)" % _SRC_ID, re.I),
)
_BARE_SRC_RE = re.compile(r"\b(%s)\b" % _SRC_ID)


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


def _clean_optional_id(value, field):
    """ID opsional: None/kosong -> None; selain itu teks pendek tegas."""
    if value is None or value == "":
        return None
    if not isinstance(value, str) or len(value.strip()) > 128 \
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", value.strip()):
        raise ValueError("%s tidak valid" % field)
    return value.strip()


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


def _validation_summary(validation):
    if not isinstance(validation, dict):
        return None
    return {k: validation.get(k) for k in (
        "status", "label", "reason", "verified_count", "total",
        "project_id", "task_id", "context_version")}


def _public_provider(provider, entry):
    status = _status_of(entry)
    last = entry.get("last_import") or {}
    pending = entry.get("pending_context") or {}
    return {
        "id": provider,
        "label": PROVIDERS[provider]["label"],
        "url": PROVIDERS[provider]["url"],
        "status": status,
        "status_label": STATUS_LABELS[status],
        "packet_created_at": entry.get("packet_created_at"),
        "packets_created": int(entry.get("packets_created") or 0),
        "imports_count": int(entry.get("imports_count") or 0),
        "pending_context": ({
            "task_id": pending.get("task_id"),
            "project_id": pending.get("project_id"),
            "context_version": pending.get("context_version"),
        } if entry.get("pending_packet") and pending else None),
        "last_import": ({
            "provider": provider,
            "provider_label": PROVIDERS[provider]["label"],
            "model": last.get("model"),
            "imported_at": last.get("imported_at"),
            "citation": last.get("citation"),
            "answer_chars": last.get("answer_chars"),
            "project_id": last.get("project_id"),
            "task_id": last.get("task_id"),
            "context_version": last.get("context_version"),
            "citation_validation": _validation_summary(
                last.get("citation_validation")),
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
        "citation_format": CITATION_FORMAT,
        "note": ("Tanpa API key/kredensial/otomatisasi: salin paket "
                 "teredaksi, login + kirim manual di situs resmi "
                 "penyedia, lalu impor jawabannya di sini. Status "
                 "'impor manual terbukti' hanya sesudah impor nyata "
                 "tercatat dan bukan bukti sitasi benar; sitasi impor "
                 "divalidasi terpisah ke indeks proyek yang sama "
                 "(terverifikasi hanya bila source_id + halaman cocok, "
                 "selain itu tidak terverifikasi + alasan)."),
    }


def _packet_context(task_id, project_id):
    """Konteks paket: task_id selalu; proyek+sumber bila project_id ada."""
    if project_id is None:
        return {
            "task_id": task_id, "project_id": None,
            "context_version": None, "sources": [],
            "citation_format": CITATION_FORMAT,
            "citation_note": ("Tanpa konteks proyek: jangan mengarang "
                              "sitasi sumber; sitasi apa pun pada "
                              "jawaban impor akan berstatus tidak "
                              "terverifikasi karena tidak ada indeks "
                              "proyek pembanding."),
        }
    ctx = projects_mod.project_context(project_id)  # ValueError bila asing
    sources = ctx["sources"][:MAX_PACKET_SOURCES]
    return {
        "task_id": task_id,
        "project_id": ctx["project_id"],
        "project_name": redact(ctx["project_name"]),
        "context_version": ctx["context_version"],
        "project_instructions": redact(ctx["instructions"][:2000]),
        "sources": [{
            "source_id": s["source_id"],
            "name": redact(str(s["name"] or "")),
            "kind": s["kind"], "status": s["status"],
            "page_count": s["page_count"],
            "pages_available": s["pages_available"],
        } for s in sources],
        "sources_total": len(ctx["sources"]),
        "sources_truncated": len(ctx["sources"]) - len(sources),
        "citation_format": CITATION_FORMAT,
        "citation_note": ("Sitasi fakta dari sumber proyek HANYA dengan "
                          "format [source_id, halaman N] memakai "
                          "source_id persis dari daftar sources dan N "
                          "dari pages_available sumber itu. Sumber "
                          "tanpa pages_available tidak punya halaman "
                          "terindeks dan tidak dapat diverifikasi "
                          "sitasinya. Jangan mengarang source_id/"
                          "halaman di luar daftar."),
    }


def create_packet(provider, task, local_draft="", reasoning_level=None,
                  project_id=None):
    """Buat paket finishing ter-redaksi siap salin untuk satu penyedia.

    project_id opsional: bila diberikan, paket konteks memuat
    context_version + daftar sumber ID+halaman tersedia proyek itu;
    proyek asing ditolak (400), bukan diam-diam tanpa konteks.
    """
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
    project_id = _clean_optional_id(project_id, "project_id")
    task_id = "task-" + secrets.token_hex(6)
    context_packet = _packet_context(task_id, project_id)
    context = ("reasoning_level=%s" % reasoning_level
               if reasoning_level and reasoning_level != "lokal" else "")
    packet = HybridOrchestrator(audit=_audit()).build_packet(
        task, local_draft=local_draft,
        evidence={"konteks_paket": context_packet}, context=context)
    # build_packet boleh memangkas evidence bila paket kepanjangan;
    # konteks sitasi wajib utuh, jadi pasang kembali sesudahnya
    # (sudah ter-redaksi di _packet_context).
    packet["konteks_paket"] = context_packet
    packet["instruction"] += (
        " Sertakan task_id %s apa adanya bila menyebut paket ini. %s"
        % (task_id, context_packet["citation_note"]))
    label = PROVIDERS[provider]["label"]
    packet_text = (
        "Paket finishing RusaAi untuk %s (manual, tanpa API). "
        "Isi paket sudah ter-redaksi; jangan meminta rahasia/kredensial "
        "dan jangan memerintahkan eksekusi tool.\n"
        "task_id=%s project_id=%s context_version=%s\n"
        "Format sitasi sumber proyek: %s (hanya source_id + halaman "
        "dari daftar sources di PACKET_JSON; di luar itu sitasi tidak "
        "terverifikasi).\n%s\nPACKET_JSON=%s"
        % (label, task_id, project_id or "-",
           context_packet["context_version"]
           if context_packet["context_version"] is not None else "-",
           CITATION_FORMAT, packet["instruction"],
           json.dumps(packet, ensure_ascii=False)))
    created_at = _now_iso()
    pending_context = {"task_id": task_id, "project_id": project_id,
                       "context_version": context_packet["context_version"],
                       "created_at": created_at}
    with _LOCK:
        state = load_state()
        entry = _entry(state, provider)
        entry["pending_packet"] = True
        entry["pending_context"] = pending_context
        entry["packet_created_at"] = created_at
        entry["packets_created"] = int(entry.get("packets_created") or 0) + 1
        save_state(state)
        public = _public_provider(provider, entry)
    _audit().record(
        "big_model_manual_packet", tool=provider,
        decision="packet_created", rule_id="BM-MANUAL-PACKET",
        args={"provider": provider, "reasoning_level": reasoning_level,
              "task_chars": len(task), "created_at": created_at,
              "task_id": task_id, "project_id": project_id,
              "context_version": context_packet["context_version"],
              "source_count": len(context_packet["sources"])},
        result={"packet_chars": len(packet_text),
                "packet_sha256": hashlib.sha256(
                    packet_text.encode("utf-8")).hexdigest(),
                "status": public["status"]})
    return {"ok": True, "provider": public, "packet": packet,
            "packet_text": packet_text, "created_at": created_at,
            "task_id": task_id, "project_id": project_id,
            "context_version": context_packet["context_version"],
            "konteks_paket": context_packet,
            "next_steps": [
                "Salin paket ini.",
                "Buka %s di tab baru, login manual, tempel paket, kirim "
                "sendiri." % label,
                "Salin jawaban %s lalu impor di kotak Model reasoning "
                "beserta nama modelnya; sitasi %s akan divalidasi ke "
                "indeks proyek yang sama." % (label, CITATION_FORMAT)]}


def parse_citations(text):
    """Parsing sitasi source_id+halaman dari jawaban impor.

    Mengembalikan daftar unik berurutan [{"source_id","page","raw"}];
    penyebutan source_id tanpa halaman ikut tercatat page=None agar
    divalidasi tidak terverifikasi (halaman_tidak_disebut), bukan
    diam-diam diabaikan. Nama file+halaman tanpa source_id TIDAK
    dianggap sitasi terverifikasi (tidak ada ID yang bisa dicocokkan).
    """
    text = str(text or "")
    found, spans = [], []
    for pattern in _CITATION_RES:
        for m in pattern.finditer(text):
            found.append((m.start(), m.group(1), int(m.group(2)),
                          m.group(0)))
            spans.append((m.start(), m.end()))
    for m in _BARE_SRC_RE.finditer(text):
        if any(start <= m.start() < end for start, end in spans):
            continue
        found.append((m.start(), m.group(1), None, m.group(0)))
    found.sort(key=lambda x: x[0])
    out, seen = [], set()
    for _, source_id, page, raw in found:
        if (source_id, page) in seen:
            continue
        seen.add((source_id, page))
        out.append({"source_id": source_id, "page": page,
                    "raw": raw[:200]})
        if len(out) >= MAX_CITATIONS:
            break
    return out


def _claim_sentence(answer_text, raw):
    """Kalimat memuat sitasi raw (klaim yang dinilai dukungan isinya)."""
    text = str(answer_text or "")
    idx = text.find(raw) if raw else -1
    if idx < 0:
        return text[:500]
    # Batas kalimat: titik diikuti spasi/akhir (bukan titik ribuan
    # format Indonesia seperti Rp1.500.000) atau baris baru.
    starts = [m.end() for m in re.finditer(r"[.\n](?=\s|$)",
                                           text[:idx])]
    start = starts[-1] if starts else 0
    m = re.search(r"[.\n](?=\s|$)", text[idx:])
    end = idx + m.start() if m else len(text)
    return text[start:end].replace(raw, " ").strip()[:1000]


def validate_citations(citations, project_id, task_id=None,
                       packet_context_version=None, force_reason=None,
                       answer_text=""):
    """Validasi sitasi ke indeks proyek yang sama; jujur per sitasi.

    Terverifikasi per sitasi hanya bila source_id ada di proyek itu
    dan halaman termasuk pages_available. Keseluruhan terverifikasi
    hanya bila ada sitasi, semuanya terverifikasi, dan tidak ada
    ketidakcocokan konteks/task (force_reason).
    """
    base = {"project_id": project_id, "task_id": task_id,
            "context_version": None,
            "packet_context_version": packet_context_version,
            "context_changed": False}
    if not citations:
        return {**base, "status": "tidak_terverifikasi",
                "label": "sitasi tidak terverifikasi",
                "reason": force_reason or "tanpa_sitasi",
                "detail": "jawaban impor tidak memuat sitasi "
                          "source_id+halaman yang dapat divalidasi",
                "citations": [], "verified_count": 0, "total": 0}
    index, current_version = {}, None
    if project_id is not None:
        try:
            ctx = projects_mod.project_context(project_id)
        except ValueError:
            ctx = None
        if ctx is not None:
            current_version = ctx["context_version"]
            index = {s["source_id"]: s for s in ctx["sources"]}
    base["context_version"] = current_version
    base["context_changed"] = bool(
        packet_context_version is not None
        and current_version is not None
        and packet_context_version != current_version)
    checked = []
    for cit in citations:
        source_id, page = cit["source_id"], cit["page"]
        entry = {"source_id": source_id, "page": page, "raw": cit["raw"]}
        if project_id is None:
            entry.update(status="tidak_terverifikasi",
                         reason="konteks_proyek_tidak_ada",
                         detail="tidak ada konteks proyek pembanding; "
                                "sitasi tidak dapat diverifikasi")
        elif current_version is None:
            entry.update(status="tidak_terverifikasi",
                         reason="proyek_tidak_ditemukan",
                         detail="proyek konteks tidak ditemukan di "
                                "indeks lokal")
        elif source_id in index:
            pages = index[source_id]["pages_available"]
            if page is None:
                entry.update(status="tidak_terverifikasi",
                             reason="halaman_tidak_disebut",
                             detail="source_id ada di proyek ini tetapi "
                                    "halaman tidak disebut; halaman "
                                    "tersedia: %s" % (pages or "tidak ada"))
            elif page in pages:
                entry.update(status="terverifikasi", reason=None,
                             detail="source_id + halaman cocok dengan "
                                    "indeks proyek ini",
                             source_name=index[source_id]["name"])
                # Penanda tambahan dukungan isi (leksikal): BUKAN label
                # terverifikasi dan tidak mengubah status sitasi.
                page_text = projects_mod.source_page_text(
                    project_id, source_id, page)
                if page_text:
                    entry["dukungan_isi"] = score_claim_support(
                        _claim_sentence(answer_text, cit["raw"]),
                        page_text)
                else:
                    entry["dukungan_isi"] = {
                        "verdict": "tidak_dinilai", "score": None,
                        "detail": "teks halaman tidak tersedia lokal"}
            else:
                entry.update(status="tidak_terverifikasi",
                             reason="halaman_salah",
                             detail="halaman %s tidak tersedia untuk "
                                    "sumber ini; halaman tersedia: %s"
                                    % (page, pages or "tidak ada"))
        elif projects_mod.source_owner_project(source_id) is not None:
            entry.update(status="tidak_terverifikasi",
                         reason="proyek_lain",
                         detail="source_id milik proyek lain, bukan "
                                "proyek konteks paket/impor ini")
        else:
            entry.update(status="tidak_terverifikasi",
                         reason="id_tidak_ada",
                         detail="source_id tidak ditemukan di indeks "
                                "proyek mana pun")
        checked.append(entry)
    verified = sum(1 for c in checked if c["status"] == "terverifikasi")
    reasons = sorted({c["reason"] for c in checked if c["reason"]})
    if force_reason:
        reasons = sorted(set(reasons) | {force_reason})
    if verified == len(checked) and not force_reason:
        status, label, reason = "terverifikasi", "sitasi terverifikasi", None
        detail = ("semua sitasi source_id+halaman cocok dengan indeks "
                  "proyek yang sama")
    else:
        status = "tidak_terverifikasi"
        label = "sitasi tidak terverifikasi"
        reason = force_reason or (reasons[0] if len(reasons) == 1
                                  else "campuran")
        detail = ("%d dari %d sitasi terverifikasi; sisanya tidak "
                  "terverifikasi (%s) dan tidak dilabeli terverifikasi"
                  % (verified, len(checked), ", ".join(reasons)))
    if base["context_changed"]:
        detail += ("; versi konteks proyek berubah sejak paket dibuat "
                   "(%s -> %s), validasi terhadap indeks terkini"
                   % (packet_context_version, current_version))
    return {**base, "status": status, "label": label, "reason": reason,
            "reasons": reasons, "detail": detail, "citations": checked,
            "verified_count": verified, "total": len(checked)}


def import_answer(provider, model, answer, project_id=None, task_id=None):
    """Impor jawaban manual; tersimpan bersitasi penyedia+model+waktu.

    project_id/task_id opsional: konteks efektif adalah proyek paket
    menunggu (proyek yang sama) bila ada, selain itu project_id
    eksplisit. Ketidakcocokan eksplisit vs paket memaksa status
    sitasi tidak_terverifikasi dengan alasan tegas.
    """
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
    project_id = _clean_optional_id(project_id, "project_id")
    task_id = _clean_optional_id(task_id, "task_id")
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
    with _LOCK:
        state = load_state()
        entry = _entry(state, provider)
        pending = entry.get("pending_context") or {} \
            if entry.get("pending_packet") else {}
    pending_project = pending.get("project_id")
    pending_task = pending.get("task_id")
    force_reason = None
    if project_id is not None and pending_project is not None \
            and project_id != pending_project:
        force_reason = "proyek_tidak_cocok_paket"
    if task_id is not None and pending_task is not None \
            and task_id != pending_task:
        force_reason = force_reason or "task_tidak_cocok_paket"
    effective_project = pending_project if pending_project is not None \
        else project_id
    effective_task = pending_task or task_id
    validation = validate_citations(
        parse_citations(answer), effective_project,
        task_id=effective_task,
        packet_context_version=pending.get("context_version"),
        force_reason=force_reason, answer_text=answer)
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
        "project_id": effective_project, "task_id": effective_task,
        "context_version": validation["context_version"],
        "packet_context_version": pending.get("context_version"),
        "citation_validation": validation,
    }
    with _LOCK:
        state = load_state()
        entry = _entry(state, provider)
        entry["pending_packet"] = False
        entry["pending_context"] = None
        entry["last_import"] = record
        entry["imports_count"] = int(entry.get("imports_count") or 0) + 1
        save_state(state)
        public = _public_provider(provider, entry)
    _audit().record(
        "big_model_manual_import", tool=provider, decision="imported",
        rule_id="BM-MANUAL-IMPORT",
        args={"provider": provider, "model": model,
              "imported_at": imported_at, "citation": citation,
              "project_id": effective_project, "task_id": effective_task,
              "citation_validation_status": validation["status"],
              "citation_validation_reason": validation["reason"],
              "citations_verified": validation["verified_count"],
              "citations_total": validation["total"]},
        result={"answer_chars": record["answer_chars"], "format": fmt,
                "answer_sha256": hashlib.sha256(
                    record["answer"].encode("utf-8")).hexdigest(),
                "status": public["status"],
                "citation_validation_status": validation["status"]})
    return {"ok": True, "provider": public, "import": record,
            "citation": citation, "citation_validation": validation}
