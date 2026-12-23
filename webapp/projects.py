"""Chat Project RusaAi (v1.7.0): proyek + upload sumber + chat proyek.

Pola umum proyek chat (tanpa merek pihak lain): tiap proyek punya
instruksi + sumber terupload; banyak chat di dalam proyek memakai
sumber dan instruksi yang sama, terisolasi dari chat orchestrator
umum dan antarproyek. Jawaban dari indeks lokal ringan (teks
terekstrak + pencarian kata kunci, peringkat cuplikan) dan menyebut
sumber yang dipakai; tidak ada cuplikan cocok = jawab jujur tidak
ditemukan, tidak mengarang. Mesin deterministik lokal dilabeli jujur.

Sumber tersimpan lokal di state webapp mesin pengguna. Di Mode Flow
sumber dinyatakan berada di VPS Mode Flow sendiri BILA terhubung —
saat ini NOT VERIFIED, tidak diklaim sudah di VPS.
Keamanan: batas ukuran/jenis, nama file disanitasi, isi upload tidak
pernah dieksekusi, cuplikan teredaksi sebelum reasoning model besar.
"""
import base64
import re
import secrets
import time
import zlib

from .features import (big_model_status, load_state, save_state,
                       state_locked)

MAX_FILE_BYTES = 1024 * 1024
MAX_IMAGE_BYTES = 512 * 1024
MAX_TEXT_STORE = 200_000
TEXT_EXT = {".txt", ".md", ".csv", ".json"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}
DOC_EXT = {".pdf", ".docx"}
ALLOWED_EXT = TEXT_EXT | IMAGE_EXT | DOC_EXT


def _projects(state):
    items = state.setdefault("projects", [])
    if not isinstance(items, list):
        items = []
        state["projects"] = items
    return items


def _find(state, pid):
    return next((p for p in _projects(state) if p.get("id") == pid), None)


def _pages_available(s):
    """Halaman terindeks yang benar-benar ada (1-based); [] bila tidak ada."""
    return list(range(1, len(s.get("pages") or []) + 1))


def _source_index_entry(s):
    """Entri indeks sitasi satu sumber: ID + halaman tersedia saja."""
    pages = _pages_available(s)
    return {"source_id": s.get("id"), "name": s.get("name"),
            "kind": s.get("kind"), "status": s.get("status"),
            "page_count": len(pages) if pages else None,
            "pages_available": pages}


def project_context(pid):
    """Konteks proyek untuk paket model besar + validasi sitasi impor.

    Mengembalikan project_id, context_version, instruksi, dan daftar
    sumber (source_id + halaman tersedia). Isi sumber TIDAK ikut di
    sini; pemanggil meredaksi nama/instruksi sebelum keluar mesin.
    Proyek tidak ditemukan -> ValueError (jujur, bukan konteks kosong).
    """
    p = _find(load_state(), pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    return {"project_id": p["id"], "project_name": p.get("name", ""),
            "context_version": int(p.get("context_version") or 1),
            "instructions": p.get("instructions", ""),
            "sources": [_source_index_entry(s)
                        for s in p.get("sources") or []]}


def source_page_text(pid, source_id, page):
    """Teks halaman terindeks sumber proyek ini, atau None.

    Hanya untuk penanda dukungan isi sitasi lokal; tidak keluar mesin.
    """
    p = _find(load_state(), pid)
    if p is None or not isinstance(page, int):
        return None
    for s in p.get("sources") or []:
        if s.get("id") == source_id:
            pages = s.get("pages") or []
            if 1 <= page <= len(pages):
                return pages[page - 1]
            return None
    return None


def source_owner_project(source_id):
    """project_id pemilik source_id di indeks lokal, atau None."""
    for p in _projects(load_state()):
        if any(s.get("id") == source_id for s in p.get("sources") or []):
            return p.get("id")
    return None


def _public_source(s):
    out = {k: s[k] for k in ("id", "name", "size", "kind", "status",
                             "created_at") if k in s}
    if s.get("kind") == "gambar":
        out["preview"] = s.get("data_url")
        out["note"] = "gambar tersimpan lokal; belum dianalisis model"
    elif s.get("text"):
        out["excerpt"] = s["text"][:400]
        if s.get("pages"):
            out["page_count"] = len(s["pages"])
            out["pages_available"] = _pages_available(s)
            out["note"] = "PDF terindeks lokal (ekstraksi teks stdlib); sitasi menyebut halaman"
    else:
        out["note"] = s.get("note") or "tersimpan, belum terindeks teks"
    return out


def _bump_context(p):
    p["context_version"] = int(p.get("context_version") or 1) + 1
    return p["context_version"]


def _public_project(p, detail=False):
    out = {"id": p["id"], "name": p["name"],
           "instructions": p.get("instructions", ""),
           "source_count": len(p.get("sources") or []),
           "chat_count": len(p.get("chats") or []),
           "created_at": p.get("created_at"),
           "context_version": int(p.get("context_version") or 1),
           "decision_count": len(p.get("decisions") or []),
           "agent_count": len(p.get("agents") or [])}
    if detail:
        out["sources"] = [_public_source(s) for s in p.get("sources") or []]
        out["chats"] = [{"id": c["id"], "title": c["title"],
                         "message_count": len(c.get("messages") or [])}
                        for c in p.get("chats") or []]
    return out


def list_projects():
    state = load_state()
    return {"ok": True,
            "projects": [_public_project(p) for p in _projects(state)],
            "storage": "lokal di state webapp mesin ini; Mode Flow: "
                       "sumber di VPS Mode Flow sendiri bila terhubung "
                       "(saat ini NOT VERIFIED, belum di VPS)",
            "limits": {"max_file_bytes": MAX_FILE_BYTES,
                       "max_image_bytes": MAX_IMAGE_BYTES,
                       "allowed": sorted(ALLOWED_EXT)}}


def create_project(name, instructions=""):
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        raise ValueError("nama proyek wajib teks maks 120 karakter")
    if not isinstance(instructions, str) or len(instructions) > 2000:
        raise ValueError("instruksi proyek maks 2000 karakter")
    state = load_state()
    p = {"id": "prj-" + secrets.token_hex(6), "name": name.strip(),
         "instructions": instructions.strip(), "sources": [], "chats": [],
         "created_at": int(time.time())}
    _projects(state).append(p)
    save_state(state)
    return {"ok": True, "project": _public_project(p, detail=True)}


def update_project(pid, name, instructions):
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        raise ValueError("nama proyek wajib teks maks 120 karakter")
    if not isinstance(instructions, str) or len(instructions) > 2000:
        raise ValueError("instruksi proyek maks 2000 karakter")
    p["name"], p["instructions"] = name.strip(), instructions.strip()
    _bump_context(p)
    save_state(state)
    return {"ok": True, "project": _public_project(p, detail=True)}


def delete_project(pid):
    state = load_state()
    items = _projects(state)
    kept = [p for p in items if p.get("id") != pid]
    if len(kept) == len(items):
        raise ValueError("proyek tidak ditemukan")
    state["projects"] = kept  # sumber + chat proyek ikut terhapus
    save_state(state)
    return {"ok": True, "deleted": pid,
            "note": "proyek beserta sumber dan chat-nya terhapus lokal"}


def project_detail(pid):
    p = _find(load_state(), pid)
    if p is None:
        return None
    return {"ok": True, "project": _public_project(p, detail=True)}


def _sanitize_name(name):
    name = re.split(r"[/\\]", str(name or ""))[-1]
    name = re.sub(r"[^\w.\- ]+", "_", name).strip(" .")
    return name[:120] or "sumber"


def _pdf_unescape(raw):
    out, i = bytearray(), 0
    while i < len(raw):
        c = raw[i]
        if c == 0x5C and i + 1 < len(raw):  # backslash
            n = raw[i + 1:i + 2]
            simple = {b"n": b"\n", b"r": b"\r", b"t": b"\t",
                      b"(": b"(", b")": b")", b"\\": b"\\"}
            if n in simple:
                out += simple[n]; i += 2; continue
            m = re.match(rb"[0-7]{1,3}", raw[i + 1:])
            if m:
                out.append(int(m.group(0), 8) & 0xFF)
                i += 1 + len(m.group(0)); continue
            i += 2; continue
        out.append(c); i += 1
    return bytes(out)


def _pdf_decode_text(raw):
    if raw[:2] in (b"\xfe\xff", b"\xff\xfe"):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace")


def extract_pdf_pages(raw):
    """Ekstraksi teks PDF lokal stdlib saja (tanpa layanan/dependensi).

    Mendukung stream tanpa kompresi dan FlateDecode, operator Tj/TJ/'/"
    dan string hex. PDF hasil pindai (gambar), terenkripsi, atau font
    tanpa peta teks mengembalikan [] — pemanggil melabeli jujur belum
    terindeks, tidak mengarang isi.
    """
    if not raw.startswith(b"%PDF-"):
        raise ValueError("file .pdf tidak diawali header %PDF-; ditolak")
    if b"/Encrypt" in raw:
        return []
    pages = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        data = m.group(1)
        header = raw[max(0, m.start() - 400):m.start()]
        if b"/FlateDecode" in header:
            try:
                data = zlib.decompress(data)
            except zlib.error:
                try:
                    data = zlib.decompressobj(-zlib.MAX_WBITS).decompress(data)
                except zlib.error:
                    continue
        if b"BT" not in data and b"Tj" not in data and b"TJ" not in data:
            continue
        parts = []
        # String literal (...) Tj / ' / " dan array [...] TJ, string hex <..> Tj
        token_re = re.compile(
            rb"\((?:\\.|[^\\()])*\)\s*(?:Tj|'|\")"
            rb"|\[(?:[^\[\]]|\\.)*\]\s*TJ"
            rb"|<([0-9A-Fa-f\s]+)>\s*Tj"
            rb"|(-?\d+(?:\.\d+)?)\s+(?:Td|TD|T\*)")
        for t in token_re.finditer(data):
            tok = t.group(0)
            if tok.rstrip().endswith((b"Td", b"TD", b"T*")):
                parts.append("\n"); continue
            if t.group(1) is not None:
                hexs = re.sub(rb"\s+", b"", t.group(1))
                if len(hexs) % 2:
                    hexs += b"0"
                try:
                    parts.append(_pdf_decode_text(bytes.fromhex(hexs.decode())))
                except ValueError:
                    continue
                continue
            for lit in re.finditer(rb"\((?:\\.|[^\\()])*\)", tok):
                parts.append(_pdf_decode_text(_pdf_unescape(lit.group(0)[1:-1])))
            parts.append(" ")
        text = re.sub(r"[ \t]+", " ", "".join(parts))
        text = "\n".join(line.strip() for line in text.splitlines())
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if text:
            pages.append(text)
    return pages


def upload_source(pid, filename, content_b64):
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    name = _sanitize_name(filename)
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED_EXT:
        raise ValueError("jenis file ditolak (%s); diizinkan: %s"
                         % (ext or "tanpa ekstensi",
                            ", ".join(sorted(ALLOWED_EXT))))
    if not isinstance(content_b64, str) or not content_b64:
        raise ValueError("isi file (base64) wajib ada")
    try:
        raw = base64.b64decode(content_b64, validate=True)
    except Exception:
        raise ValueError("isi file bukan base64 sah")
    limit = MAX_IMAGE_BYTES if ext in IMAGE_EXT else MAX_FILE_BYTES
    if len(raw) > limit:
        raise ValueError("file melebihi batas %d byte untuk jenis ini" % limit)
    if not raw:
        raise ValueError("file kosong ditolak")
    source = {"id": "src-" + secrets.token_hex(6), "name": name,
              "size": len(raw), "created_at": int(time.time())}
    if ext in TEXT_EXT:
        text = raw.decode("utf-8", errors="replace")
        source.update(kind="teks", status="terindeks lokal",
                      text=text[:MAX_TEXT_STORE])
    elif ext in IMAGE_EXT:
        mime = {"png": "image/png", "jpg": "image/jpeg",
                "jpeg": "image/jpeg", "webp": "image/webp"}[ext[1:]]
        source.update(kind="gambar", status="tersimpan lokal",
                      data_url="data:%s;base64,%s" % (mime, content_b64))
    elif ext == ".pdf":
        pages = extract_pdf_pages(raw)
        if pages:
            text = "\n\n".join(pages)
            source.update(kind="pdf", status="terindeks lokal",
                          text=text[:MAX_TEXT_STORE],
                          pages=[pg[:MAX_TEXT_STORE] for pg in pages])
        else:
            source.update(kind="pdf",
                          status="tersimpan, belum terindeks teks",
                          note="PDF tanpa teks terekstrak lokal (pindaian/"
                               "terenkripsi/font tanpa peta teks); isi "
                               "tidak dikarang")
    else:
        source.update(kind="dokumen", status="tersimpan, belum terindeks teks")
    p.setdefault("sources", []).append(source)
    _bump_context(p)
    save_state(state)
    return {"ok": True, "source": _public_source(source)}


def delete_source(pid, source_id):
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    kept = [s for s in p.get("sources") or [] if s.get("id") != source_id]
    if len(kept) == len(p.get("sources") or []):
        raise ValueError("sumber tidak ditemukan")
    p["sources"] = kept
    _bump_context(p)
    save_state(state)
    return {"ok": True, "deleted": source_id}


def create_chat(pid, title=""):
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    chat = {"id": "pch-" + secrets.token_hex(6),
            "title": (title or "Chat proyek").strip()[:120] or "Chat proyek",
            "messages": [], "created_at": int(time.time())}
    p.setdefault("chats", []).append(chat)
    save_state(state)
    return {"ok": True, "chat": {"id": chat["id"], "title": chat["title"],
                                 "messages": []}}


def chat_detail(pid, chat_id):
    p = _find(load_state(), pid)
    if p is None:
        return None
    chat = next((c for c in p.get("chats") or [] if c.get("id") == chat_id),
                None)
    if chat is None:
        return None
    return {"ok": True, "chat": chat,
            "project": _public_project(p)}


_STOP = set("apa siapa kapan dimana mengapa bagaimana yang dan atau di ke "
            "dari untuk dengan adalah ini itu pada dalam tidak ada saya "
            "tolong jelaskan sebutkan beritahu".split())


def _search(p, question):
    words = [w for w in re.findall(r"[\w\-]+", question.casefold())
             if len(w) > 2 and w not in _STOP]
    hits = []
    for s in p.get("sources") or []:
        units = [(i + 1, pg) for i, pg in enumerate(s.get("pages") or [])] \
            or [(None, s.get("text") or "")]
        for page, text in units:
            if not text:
                continue
            for chunk in re.split(r"\n\s*\n|(?<=[.!?])\s+", text):
                chunk = " ".join(chunk.split())
                if not chunk:
                    continue
                low = chunk.casefold()
                score = sum(low.count(w) for w in words)
                if score:
                    hits.append((score, s["name"], chunk[:500], page,
                                 s.get("id")))
    hits.sort(key=lambda h: -h[0])
    seen, out = set(), []
    for score, name, chunk, page, source_id in hits:
        if (name, page, chunk) in seen:
            continue
        seen.add((name, page, chunk))
        hit = {"source": name, "source_id": source_id,
               "snippet": chunk, "score": score}
        if page:
            hit["page"] = page
            # Nama+halaman untuk manusia, [source_id, halaman N] format
            # kanonis yang bisa divalidasi mesin (impor model besar).
            hit["citation"] = "%s, halaman %d [%s, halaman %d]" % (
                name, page, source_id, page)
        elif source_id:
            hit["citation"] = "%s [%s]" % (name, source_id)
        out.append(hit)
        if len(out) >= 3:
            break
    return out


def project_chat(pid, chat_id, message, reasoning_level="lokal"):
    if not isinstance(message, str) or not message.strip() \
            or len(message) > 2000:
        raise ValueError("message wajib teks maks 2000 karakter")
    if reasoning_level not in ("lokal", "standar", "lebih_besar"):
        raise ValueError("reasoning_level tidak valid")
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    chat = next((c for c in p.get("chats") or [] if c.get("id") == chat_id),
                None)
    if chat is None:
        raise ValueError("chat proyek tidak ditemukan")
    instructions = p.get("instructions", "")
    if message.strip().casefold().startswith("keputusan:"):
        text = message.strip()[len("keputusan:"):].strip()
        if not text:
            raise ValueError("isi keputusan kosong")
        decision = {"id": "dec-" + secrets.token_hex(6), "text": text,
                    "chat_id": chat["id"], "chat_title": chat["title"],
                    "at": int(time.time())}
        p.setdefault("decisions", []).append(decision)
        version = _bump_context(p)
        answer = ("Keputusan proyek tercatat dari chat \u201c%s\u201d "
                  "(%s): %s\nVersi konteks proyek naik ke %d; semua chat "
                  "proyek ini kini memakai konteks terkini."
                  % (chat["title"], chat["id"], text, version))
        chat.setdefault("messages", []).append(
            {"role": "user", "text": message, "at": int(time.time())})
        chat["messages"].append({"role": "assistant", "text": answer,
                                 "at": int(time.time()), "sources": []})
        save_state(state)
        return {"ok": True, "answer": answer, "hits": [],
                "sources_used": [], "decision": decision,
                "context_version": version,
                "instructions_applied": bool(instructions),
                "instructions": instructions,
                "reasoning_level": reasoning_level,
                "reasoning_status": "completed_local",
                "answer_kind": "keputusan tercatat deterministik lokal"}
    hits = _search(p, message)
    cross = _search_cross_chat(p, message, exclude_chat=chat["id"])
    if cross:
        hits = hits + [{"source": "chat:" + c["chat_title"],
                        "snippet": c["snippet"], "score": c["score"],
                        "chat_id": c["chat_id"],
                        "chat_title": c["chat_title"]} for c in cross]
    if hits:
        lines = ["Berdasarkan sumber proyek \u201c%s\u201d:" % p["name"]]
        for h in hits:
            if h.get("chat_id"):
                lines.append("- [sitasi chat \u201c%s\u201d (%s)] %s"
                             % (h["chat_title"], h["chat_id"], h["snippet"]))
            else:
                lines.append("- [%s] %s" % (h.get("citation") or h["source"],
                                            h["snippet"]))
        answer = "\n".join(lines)
    else:
        answer = ("Tidak ditemukan di sumber proyek \u201c%s\u201d untuk "
                  "pertanyaan itu. Saya tidak mengarang dari luar sumber "
                  "proyek; tambahkan sumber atau ubah kata kunci."
                  % p["name"])
    if instructions:
        answer += ("\n\nInstruksi proyek yang berlaku: " + instructions)
    big = big_model_status()
    reasoning_status = "completed_local"
    if reasoning_level != "lokal" and not big["configured"]:
        reasoning_status = "BLOCKED_NEEDS_BIG_MODEL"
        answer += ("\n\nReasoning model besar belum terhubung "
                   "(BLOCKED_NEEDS_BIG_MODEL); jawaban tetap dari indeks "
                   "lokal proyek.")
    elif reasoning_level != "lokal":
        reasoning_status = "finishing_tidak_dipanggil_sumber_lokal"
        answer += ("\n\nCatatan: jawaban sumber proyek disusun lokal; "
                   "paket teredaksi ke finishing hanya bila diperlukan "
                   "dan tanpa akses tool.")
    answer += ("\n\nMesin: indeks lokal deterministik proyek ini, bukan "
               "model bahasa.")
    chat.setdefault("messages", []).append(
        {"role": "user", "text": message, "at": int(time.time())})
    chat["messages"].append(
        {"role": "assistant", "text": answer, "at": int(time.time()),
         "sources": [h["source"] for h in hits]})
    chat["messages"] = chat["messages"][-200:]
    save_state(state)
    return {"ok": True, "answer": answer, "hits": hits,
            "sources_used": sorted({h["source"] for h in hits}),
            "instructions_applied": bool(instructions),
            "instructions": instructions,
            "reasoning_level": reasoning_level,
            "reasoning_status": reasoning_status,
            "context_version": int(p.get("context_version") or 1),
            "answer_kind": "indeks lokal deterministik proyek, "
                           "bukan model bahasa"}


# --- Agent AI di dalam proyek (v1.7.0) ---
AGENT_PERMISSIONS = ("baca_saja", "tulis_lokal")
_GATE_WORDS = ("publish", "publikasikan", "bayar", "beli", "checkout",
               "iklan", "kirim email", "hapus permanen", "transfer")


def _agents(p):
    return p.setdefault("agents", [])


def _public_agent(a):
    big = big_model_status()
    return {**{k: a.get(k) for k in (
        "id", "name", "role", "charter", "need", "source_ids", "skills",
        "plugins", "reasoning_level", "permission", "enabled",
        "schedule", "status", "status_reason", "active_task",
        "created_at")},
        "messages": (a.get("messages") or [])[-50:],
        "honesty": ("deterministik lokal"
                    + ("; BLOCKED_NEEDS_BIG_MODEL" if
                       a.get("reasoning_level") != "lokal"
                       and not big["configured"] else "")
                    + ("; plugin MCP NOT VERIFIED sampai endpoint "
                       "terhubung" if a.get("plugins") else ""))}


def suggest_agent(pid, need=""):
    """Usulan deterministik berlabel usulan; TIDAK dibuat diam-diam."""
    p = _find(load_state(), pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    need = (need or "").strip()[:1000]
    sources = p.get("sources") or []
    role = "produsen"
    low = (need + " " + p.get("instructions", "")).casefold()
    if any(w in low for w in ("qc", "periksa", "verifikasi", "audit")):
        role = "qc"
    elif any(w in low for w in ("riset", "pasar", "cari")):
        role = "riset"
    elif any(w in low for w in ("marketing", "konten", "promosi")):
        role = "marketing"
    return {"ok": True, "label": "USULAN deterministik — periksa/ubah "
            "lalu setujui sebelum dibuat; belum dibuat apa pun",
            "suggestion": {
                "name": "Agent " + role.capitalize() + " " + p["name"],
                "role": role,
                "charter": (need or "Membantu mengembangkan proyek "
                            + p["name"] + " sesuai instruksi proyek.")
                           + " Hanya memakai sumber proyek yang diizinkan; "
                             "sebut sumber; berhenti sebelum biaya/"
                             "publish/eksternal.",
                "need": need,
                "source_ids": [s["id"] for s in sources],
                "skills": [], "plugins": [],
                "reasoning_level": "lokal", "permission": "baca_saja",
                "schedule": None}}


def _validate_agent(p, data):
    name = data.get("name", "")
    role = data.get("role", "")
    charter = data.get("charter", "")
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        raise ValueError("nama agent wajib teks maks 120 karakter")
    if not isinstance(role, str) or not role.strip() or len(role) > 64:
        raise ValueError("peran agent wajib teks maks 64 karakter")
    if not isinstance(charter, str) or not charter.strip() \
            or len(charter) > 2000:
        raise ValueError("charter agent wajib teks maks 2000 karakter")
    source_ids = data.get("source_ids") or []
    valid = {s["id"] for s in p.get("sources") or []}
    if not isinstance(source_ids, list) \
            or any(s not in valid for s in source_ids):
        raise ValueError("sumber agent harus subset sumber proyek ini")
    skills = data.get("skills") or []
    plugins = data.get("plugins") or []
    if not isinstance(skills, list) or len(skills) > 20 \
            or any(not isinstance(x, str) or len(x) > 200 for x in skills):
        raise ValueError("skill agent tidak valid")
    if not isinstance(plugins, list) or any(
            x not in ("verity_mcp", "zero_cost_studio_mcp") for x in plugins):
        raise ValueError("plugin agent harus verity_mcp/zero_cost_studio_mcp")
    level = data.get("reasoning_level", "lokal")
    if level not in ("lokal", "standar", "lebih_besar"):
        raise ValueError("reasoning_level agent tidak valid")
    permission = data.get("permission", "baca_saja")
    if permission not in AGENT_PERMISSIONS:
        raise ValueError("izin agent harus baca_saja/tulis_lokal; gerbang "
                         "biaya/publish/eksternal selalu berlaku")
    schedule = data.get("schedule")
    if schedule is not None and not isinstance(schedule, dict):
        raise ValueError("jadwal agent harus objek atau kosong")
    return {"name": name.strip(), "role": role.strip(),
            "charter": charter.strip(),
            "need": str(data.get("need") or "")[:1000],
            "source_ids": list(dict.fromkeys(source_ids)),
            "skills": skills, "plugins": plugins,
            "reasoning_level": level, "permission": permission,
            "schedule": schedule}


def create_agent(pid, data):
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    fields = _validate_agent(p, data or {})
    agent = {"id": "agt-" + secrets.token_hex(6), **fields, "enabled": True,
             "status": "siap", "status_reason": "menunggu tugas",
             "active_task": None, "messages": [],
             "created_at": int(time.time())}
    _agents(p).append(agent)
    save_state(state)
    return {"ok": True, "agent": _public_agent(agent)}


def _find_agent(p, aid):
    return next((a for a in _agents(p) if a.get("id") == aid), None)


def update_agent(pid, aid, data):
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    a = _find_agent(p, aid)
    if a is None:
        raise ValueError("agent tidak ditemukan")
    if "enabled" in (data or {}) and "name" not in (data or {}):
        if not isinstance(data["enabled"], bool):
            raise ValueError("enabled wajib boolean")
        a["enabled"] = data["enabled"]
        a["status"] = "siap" if a["enabled"] else "nonaktif"
        a["status_reason"] = ("diaktifkan user" if a["enabled"]
                              else "dinonaktifkan user; penugasan ditolak")
    else:
        a.update(_validate_agent(p, data or {}))
    save_state(state)
    return {"ok": True, "agent": _public_agent(a)}


def duplicate_agent(pid, aid):
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    a = _find_agent(p, aid)
    if a is None:
        raise ValueError("agent tidak ditemukan")
    data = {k: a.get(k) for k in ("name", "role", "charter", "need",
            "source_ids", "skills", "plugins", "reasoning_level",
            "permission", "schedule")}
    data["name"] = (data["name"] + " (salinan)")[:120]
    return create_agent(pid, data)


def delete_agent(pid, aid):
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    kept = [a for a in _agents(p) if a.get("id") != aid]
    if len(kept) == len(_agents(p)):
        raise ValueError("agent tidak ditemukan")
    p["agents"] = kept
    save_state(state)
    return {"ok": True, "deleted": aid}


def list_agents(pid):
    p = _find(load_state(), pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    return {"ok": True, "agents": [_public_agent(a) for a in _agents(p)],
            "orchestration": "WIP maks 3, inferensi lokal maks 1 + "
            "antrean, produsen tidak meloloskan hasil sendiri (QC "
            "terpisah), handoff wajib bukti/versi/pemilik"}


@state_locked
def assign_agent(pid, aid, task, idempotency_key=None):
    if not isinstance(task, str) or not task.strip() or len(task) > 2000:
        raise ValueError("tugas agent wajib teks maks 2000 karakter")
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    a = _find_agent(p, aid)
    if a is None:
        raise ValueError("agent tidak ditemukan")
    if idempotency_key and a.get("last_idempotency_key") == idempotency_key \
            and a.get("last_handoff"):
        return {"ok": True, "status": a.get("status") or "menunggu_qc",
                "deduplicated": True,
                "answer": a["last_handoff"].get("result", ""),
                "hits": [], "handoff": a["last_handoff"],
                "agent": _public_agent(a)}
    if not a.get("enabled", True):
        a["status"] = "nonaktif"
        a["status_reason"] = "agent nonaktif; penugasan ditolak"
        save_state(state)
        return {"ok": False, "status": "DITOLAK_NONAKTIF",
                "detail": "agent nonaktif; aktifkan dulu sebelum menugaskan",
                "agent": _public_agent(a)}
    low = task.casefold()
    if any(w in low for w in _GATE_WORDS):
        a["status"] = "terblokir"
        a["status_reason"] = "menunggu persetujuan user (gerbang biaya/" \
                             "publish/eksternal)"
        a["active_task"] = task
        save_state(state)
        return {"ok": False, "status": "BLOCKED_MENUNGGU_PERSETUJUAN",
                "detail": "tugas menyentuh biaya/publish/eksternal; "
                          "berhenti menunggu persetujuan user, tidak "
                          "dieksekusi",
                "agent": _public_agent(a)}
    allowed = {s["id"] for s in p.get("sources") or []} \
        & set(a.get("source_ids") or [])
    scoped = dict(p)
    scoped["sources"] = [s for s in p.get("sources") or []
                         if s["id"] in allowed]
    hits = _search(scoped, task)
    if hits:
        result = "\n".join("- [%s] %s" % (h.get("citation") or h["source"],
                                           h["snippet"]) for h in hits)
        answer = ("Hasil agent %s untuk tugas: %s\n%s"
                  % (a["name"], task, result))
    else:
        answer = ("Agent %s tidak menemukan jawaban di sumber proyek "
                  "yang diizinkan untuk tugas itu; sumber lain/proyek "
                  "lain tidak dipakai." % a["name"])
    from . import __version__ as app_version
    handoff = {"task": task, "result": answer,
               "evidence": [{"source": h["source"],
                             "source_id": h.get("source_id"),
                             "snippet": h["snippet"],
                             **({"page": h["page"],
                                 "citation": h["citation"]}
                                if h.get("page") else
                                {"citation": h.get("citation")})}
                            for h in hits],
               "version": app_version, "owner": a["name"],
               "qc": "menunggu QC terpisah; produsen tidak meloloskan "
                     "hasil sendiri",
               "at": int(time.time())}
    a["status"] = "menunggu_qc"
    a["status_reason"] = "hasil tercatat; menunggu QC terpisah"
    a["active_task"] = task
    a.setdefault("messages", []).append(
        {"role": "user", "text": task, "at": int(time.time())})
    a["messages"].append({"role": "assistant", "text": answer,
                          "at": int(time.time()),
                          "sources": [h["source"] for h in hits]})
    a["messages"] = a["messages"][-100:]
    a["last_handoff"] = handoff
    if idempotency_key:
        a["last_idempotency_key"] = idempotency_key
    save_state(state)
    return {"ok": True, "status": "menunggu_qc", "answer": answer,
            "hits": hits, "handoff": handoff,
            "agent": _public_agent(a)}


def save_agent_template(pid, aid):
    p = _find(load_state(), pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    a = _find_agent(p, aid)
    if a is None:
        raise ValueError("agent tidak ditemukan")
    from . import templates as templates_mod
    return templates_mod.create_template({
        "name": a["name"], "category": "agent",
        "description": "Template agent proyek: " + a["role"],
        "body": a["charter"],
        "fields": {"role": a["role"],
                   "reasoning_level": a["reasoning_level"],
                   "permission": a["permission"],
                   "plugins": ",".join(a.get("plugins") or [])}})


def create_agent_from_template(pid, template_id):
    from . import templates as templates_mod
    data = templates_mod.list_templates()
    data["templates"] = [t for t in data["templates"] if t["category"] in ("agent", "worker")]
    t = next((x for x in data["templates"] if x["id"] == template_id), None)
    if t is None:
        raise ValueError("template agent/worker tidak ditemukan")
    f = t.get("fields") or {}
    return create_agent(pid, {
        "name": t["name"], "role": f.get("role") or "produsen",
        "charter": t["body"], "source_ids": [],
        "reasoning_level": f.get("reasoning_level") or "lokal",
        "permission": f.get("permission") or "baca_saja",
        "plugins": [x for x in str(f.get("plugins") or "").split(",") if x]})


# --- Integrasi antar chat dalam proyek (v1.7.0) ---
def _search_cross_chat(p, question, exclude_chat=None):
    words = [w for w in re.findall(r"[\w\-]+", question.casefold())
             if len(w) > 2 and w not in _STOP]
    hits = []
    for d in p.get("decisions") or []:
        low = d["text"].casefold()
        score = sum(low.count(w) for w in words)
        if score:
            hits.append({"score": score + 2, "chat_id": d["chat_id"],
                         "chat_title": d["chat_title"],
                         "snippet": "Keputusan: " + d["text"][:500],
                         "kind": "keputusan"})
    for c in p.get("chats") or []:
        if c.get("id") == exclude_chat:
            continue
        for m in c.get("messages") or []:
            text = " ".join(str(m.get("text", "")).split())
            low = text.casefold()
            score = sum(low.count(w) for w in words)
            if score and text:
                hits.append({"score": score, "chat_id": c["id"],
                             "chat_title": c["title"],
                             "snippet": text[:500], "kind": "pesan"})
    hits.sort(key=lambda h: -h["score"])
    seen, out = set(), []
    for h in hits:
        if h["snippet"] in seen:
            continue
        seen.add(h["snippet"])
        out.append(h)
        if len(out) >= 3:
            break
    return out


def search_project(pid, query):
    """Pencarian lintas chat proyek ini saja."""
    p = _find(load_state(), pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    q = (query or "").strip()[:200]
    if not q:
        raise ValueError("kata kunci pencarian wajib ada")
    return {"ok": True, "query": q,
            "context_version": int(p.get("context_version") or 1),
            "sources": _search(p, q),
            "chats": _search_cross_chat(p, q),
            "note": "hanya di dalam proyek ini; proyek lain/chat umum "
                    "tidak ikut membaca"}


def project_summary(pid):
    """Ringkasan proyek otomatis deterministik lokal."""
    state = load_state()
    p = _find(state, pid)
    if p is None:
        raise ValueError("proyek tidak ditemukan")
    schedules = [s for s in state.get("schedules") or []
                 if s.get("project_id") == pid or p["name"].casefold() in
                 (str(s.get("name", "")) + " " + str(s.get("task", ""))).casefold()]
    last_results = []
    for c in p.get("chats") or []:
        for m in reversed(c.get("messages") or []):
            if m.get("role") == "assistant":
                last_results.append({"chat_title": c["title"],
                                     "chat_id": c["id"],
                                     "text": str(m.get("text", ""))[:300]})
                break
    handoffs = [{"agent": a["name"], **(a.get("last_handoff") or {})}
                for a in _agents(p) if a.get("last_handoff")]
    return {"ok": True, "label": "ringkasan lokal deterministik, "
            "bukan karangan model",
            "project": _public_project(p, detail=True),
            "context_version": int(p.get("context_version") or 1),
            "decisions": p.get("decisions") or [],
            "last_results": last_results[-5:],
            "agents": [{"name": a["name"], "status": a.get("status"),
                        "status_reason": a.get("status_reason")}
                       for a in _agents(p)],
            "handoffs": handoffs,
            "schedules": [{"name": s.get("name"),
                           "enabled": s.get("enabled"),
                           "pattern": s.get("pattern")}
                          for s in schedules],
            "mechanism": "sumber/instruksi/keputusan berubah -> versi "
            "konteks proyek naik; chat lama memakai konteks terkini "
            "saat dibuka/ditanya (dibaca segar dari state proyek)"}
