"""Fitur Template RusaAi (v1.6.0): pustaka template lokal berkategori.

Template TIDAK menjalankan apa pun sendiri dan tidak melewati gerbang
biaya/publish/persetujuan: memakai template hanya mengisi composer/
form terkait, variabel {{...}} ditandai untuk diisi user. Template
jadwal yang dipakai tetap harus disimpan user sebagai jadwal dan
tunduk aturan jadwal autonomus + gerbang yang ada. State lokal saja.
Impor/ekspor JSON divalidasi skema + batas ukuran, tanpa secret.
"""
import json
import re
import secrets
import time

from .features import load_state, save_state

CATEGORIES = ("tugas", "worker", "jadwal", "proyek", "prompt", "agent")
MAX_IMPORT_BYTES = 65536
MAX_TEMPLATES = 200
_SECRET_RE = re.compile(r"(?i)token|secret|password|api.?key|cookie|auth")

BUILTIN = [
    {"id": "builtin-roadmap-harian", "builtin": True, "category": "jadwal",
     "name": "Roadmap harian",
     "description": "Jadwal harian menyusun roadmap + laporan 6 jalur.",
     "body": "Susun roadmap harian menuju {{target}}: periksa status "
             "YouTube, TikTok, Reels Facebook, Reels Instagram, Shopee "
             "Affiliate, dan seller marketplace; laporkan bukti/blocker "
             "tiap jalur dan satu langkah berikut yang paling menentukan.",
     "fields": {"pattern": "harian", "reasoning_level": "lokal",
                "worker_id": "orchestrator"}},
    {"id": "builtin-qc-produksi", "builtin": True, "category": "worker",
     "name": "QC produksi",
     "description": "Charter worker QC terpisah dari produsen.",
     "body": "Periksa hasil produksi {{produk}} dari disk/bukti nyata, "
             "bukan klaim. Vonis LOLOS/REVISI dengan alasan per kriteria; "
             "produsen tidak meloloskan hasil sendiri.",
     "fields": {"role": "qc"}},
    {"id": "builtin-riset-pasar", "builtin": True, "category": "tugas",
     "name": "Riset pasar",
     "description": "Tugas riset pasar dengan bukti dan batasan.",
     "body": "Riset pasar {{produk}} untuk {{audiens}}: kumpulkan bukti "
             "harga, pesaing, dan permintaan; pisahkan fakta terverifikasi, "
             "asumsi, dan yang belum diketahui; akhiri dengan rekomendasi "
             "uji termurah.",
     "fields": {}},
    {"id": "builtin-laporan-mingguan", "builtin": True, "category": "prompt",
     "name": "Laporan mingguan",
     "description": "Prompt laporan mingguan terstruktur.",
     "body": "Buat laporan mingguan {{proyek}} periode {{periode}}: "
             "hasil terverifikasi, angka dengan penyebut jelas, kegagalan/"
             "blocker, keputusan yang dibutuhkan, dan rencana minggu "
             "berikut. Tanpa klaim tanpa bukti.",
     "fields": {}},
    {"id": "builtin-proyek-baru", "builtin": True, "category": "proyek",
     "name": "Proyek baru",
     "description": "Kerangka proyek: tujuan, kriteria, gerbang.",
     "body": "Proyek {{nama_proyek}}: tujuan {{tujuan}}; ukuran "
             "keberhasilan terukur; batasan biaya/persetujuan; worker "
             "produsen + QC terpisah; jadwal pengerjaan; kriteria "
             "berhenti (kill-switch).",
     "fields": {}},
]


def _user_templates(state):
    items = state.setdefault("templates", [])
    if not isinstance(items, list):
        items = []
        state["templates"] = items
    return items


def _public(t):
    return {**t, "variables": sorted(set(re.findall(r"\{\{(\w+)\}\}",
                                                    t.get("body", ""))))}


def list_templates(query="", category=""):
    state = load_state()
    items = [_public(t) for t in BUILTIN + _user_templates(state)]
    if category:
        if category not in CATEGORIES:
            raise ValueError("kategori template tidak valid")
        items = [t for t in items if t["category"] == category]
    q = (query or "").casefold().strip()
    if q:
        items = [t for t in items if q in t["name"].casefold()
                 or q in t["description"].casefold()
                 or q in t["body"].casefold()]
    return {"ok": True, "categories": list(CATEGORIES), "templates": items,
            "note": "Template hanya mengisi composer/form; tidak "
                    "menjalankan apa pun dan tidak melewati gerbang "
                    "biaya/publish/persetujuan."}


def _validate(data):
    if not isinstance(data, dict):
        raise ValueError("template harus objek")
    name = data.get("name", "")
    category = data.get("category", "")
    body = data.get("body", "")
    description = data.get("description", "")
    fields = data.get("fields") or {}
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        raise ValueError("nama template wajib teks maks 120 karakter")
    if category not in CATEGORIES:
        raise ValueError("kategori harus salah satu: " + ", ".join(CATEGORIES))
    if not isinstance(body, str) or not body.strip() or len(body) > 4000:
        raise ValueError("isi template wajib teks maks 4000 karakter")
    if not isinstance(description, str) or len(description) > 400:
        raise ValueError("deskripsi maks 400 karakter")
    if not isinstance(fields, dict) or len(fields) > 20:
        raise ValueError("fields harus objek maks 20 kunci")
    for k, v in fields.items():
        if _SECRET_RE.search(str(k)):
            raise ValueError("fields tidak boleh memuat secret (%s)" % k)
        if not isinstance(v, (str, int, float, bool)) or (
                isinstance(v, str) and len(v) > 500):
            raise ValueError("nilai fields tidak valid (%s)" % k)
    return {"name": name.strip(), "category": category, "body": body,
            "description": description.strip(), "fields": fields}


def create_template(data):
    fields = _validate(data)
    state = load_state()
    items = _user_templates(state)
    if len(items) >= MAX_TEMPLATES:
        raise ValueError("batas %d template pengguna tercapai" % MAX_TEMPLATES)
    t = {"id": "tpl-" + secrets.token_hex(6), "builtin": False,
         "created_at": int(time.time()), **fields}
    items.append(t)
    save_state(state)
    return {"ok": True, "template": _public(t)}


def _find(state, tid):
    for t in _user_templates(state):
        if t.get("id") == tid:
            return t
    return None


def update_template(tid, data):
    state = load_state()
    t = _find(state, tid)
    if t is None:
        raise ValueError("template pengguna tidak ditemukan "
                         "(bawaan tidak bisa diubah; duplikat dulu)")
    t.update(_validate(data))
    save_state(state)
    return {"ok": True, "template": _public(t)}


def duplicate_template(tid):
    source = next((t for t in BUILTIN if t["id"] == tid), None)
    state = load_state()
    if source is None:
        source = _find(state, tid)
    if source is None:
        raise ValueError("template tidak ditemukan")
    data = {k: source[k] for k in ("name", "category", "body",
                                    "description", "fields")}
    data["name"] = (data["name"] + " (salinan)")[:120]
    return create_template(data)


def delete_template(tid):
    state = load_state()
    items = _user_templates(state)
    kept = [t for t in items if t.get("id") != tid]
    if len(kept) == len(items):
        raise ValueError("template pengguna tidak ditemukan "
                         "(bawaan tidak bisa dihapus)")
    state["templates"] = kept
    save_state(state)
    return {"ok": True, "deleted": tid}


def create_from_existing(kind, source_id):
    """Simpan template dari jadwal/worker yang ada (tidak menjalankan)."""
    state = load_state()
    if kind == "jadwal":
        src = next((s for s in state.get("schedules") or []
                    if s.get("id") == source_id), None)
        if src is None:
            raise ValueError("jadwal tidak ditemukan")
        return create_template({
            "name": src.get("name") or "Jadwal tanpa nama",
            "category": "jadwal",
            "description": "Disimpan dari jadwal yang ada.",
            "body": src.get("task") or "",
            "fields": {"pattern": src.get("pattern") or "sekali",
                       "reasoning_level": src.get("reasoning_level") or "lokal",
                       "worker_id": src.get("worker_id") or "orchestrator"}})
    if kind == "worker":
        orch = state.get("orchestrator") or {}
        src = next((w for w in orch.get("workers") or []
                    if w.get("id") == source_id), None)
        if src is None:
            raise ValueError("worker tidak ditemukan")
        return create_template({
            "name": src.get("name") or "Worker tanpa nama",
            "category": "worker",
            "description": "Disimpan dari worker yang ada.",
            "body": src.get("charter") or src.get("role") or "",
            "fields": {"role": src.get("role") or ""}})
    raise ValueError("jenis sumber harus jadwal/worker")


def export_templates():
    state = load_state()
    items = [{k: t[k] for k in ("name", "category", "body", "description",
                                 "fields") if k in t}
             for t in _user_templates(state)]
    return {"ok": True, "format": "rusaai-templates", "version": 1,
            "templates": items,
            "note": "ekspor hanya template pengguna, tanpa secret"}


def import_templates(payload):
    raw = json.dumps(payload or {})
    if len(raw.encode("utf-8")) > MAX_IMPORT_BYTES:
        raise ValueError("file impor melebihi batas %d byte" % MAX_IMPORT_BYTES)
    if not isinstance(payload, dict) or payload.get("format") != "rusaai-templates":
        raise ValueError("format file tidak sah: wajib objek "
                         "rusaai-templates")
    items = payload.get("templates")
    if not isinstance(items, list) or len(items) > MAX_TEMPLATES:
        raise ValueError("templates harus daftar maks %d" % MAX_TEMPLATES)
    validated = [_validate(t) for t in items]  # semua sah dulu, baru simpan
    state = load_state()
    current = _user_templates(state)
    if len(current) + len(validated) > MAX_TEMPLATES:
        raise ValueError("impor melebihi batas %d template" % MAX_TEMPLATES)
    for fields in validated:
        current.append({"id": "tpl-" + secrets.token_hex(6),
                        "builtin": False, "created_at": int(time.time()),
                        **fields})
    save_state(state)
    return {"ok": True, "imported": len(validated)}
