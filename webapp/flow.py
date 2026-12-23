"""Mode Flow, fitur premium RusaAi (v1.6.0): RusaAi memiliki VPS sendiri.

Mode Flow adalah fitur premium RusaAi (BUKAN Google Flow). Dua mode:
- Lokal: semua di PC pengguna seperti sebelumnya.
- Flow: Verity MCP + Zero-Cost Studio MCP + worker berat + jadwal
  autonomus berjalan di VPS Mode Flow milik pengguna; RusaAi lokal tetap
  orchestrator/klien lewat backend gateway lokal ini. Browser tidak
  pernah memegang token dan tidak langsung ke VPS.

Kejujuran: VPS Mode Flow nyata belum terverifikasi hidup/terhubung.
Tanpa endpoint terkonfigurasi env statusnya NOT VERIFIED/belum
terhubung; memilih Mode Flow saat VPS mati/belum terhubung TIDAK
mengklaim premium aktif — status partial_or_blocked, pekerjaan lokal
tetap jalan. Tidak ada pembelian VPS/biaya dari aplikasi ini;
konfigurasi hanya environment variable yang sudah ada
(RUSAAI_VERITY_MCP_URL/_TOKEN + RUSAAI_STUDIO_MCP_URL/_TOKEN).
"""
import os
import time
from concurrent.futures import ThreadPoolExecutor

from .features import (load_state, plugin_enabled, save_state,
                       state_lock, state_locked)
from .remote_mcp import (ENV_STUDIO_TOKEN, ENV_STUDIO_URL, ENV_VERITY_TOKEN,
                         ENV_VERITY_URL, endpoint_display, probe_remote)

FLOW_MODES = ("lokal", "flow")


def flow_mode(state=None):
    state = state if state is not None else load_state()
    mode = state.get("flow_mode", "lokal")
    return mode if mode in FLOW_MODES else "lokal"


@state_locked
def set_flow_mode(mode):
    if mode not in FLOW_MODES:
        raise ValueError("Mode Flow tidak valid (lokal/flow)")
    state = load_state()
    state["flow_mode"] = mode
    return save_state(state)


def _probe(plugin_id, label, env_url, env_token, state):
    url = os.environ.get(env_url, "").strip()
    if not plugin_enabled(plugin_id, state):
        return {"label": label, "configured": bool(url),
                "auth_configured": bool(os.environ.get(env_token, "").strip()),
                "endpoint": endpoint_display(url) if url else None,
                "env_url": env_url, "env_token": env_token,
                "enabled": False, "ok": False, "status": "NONAKTIF",
                "tools": [], "tool_count": 0,
                "detail": "saklar plugin nonaktif di UI; endpoint tidak di-probe"}
    result = probe_remote(label, env_url, env_token)
    result["enabled"] = True
    return result


def _local_counts(state):
    orch = state.get("orchestrator") or {}
    tasks = orch.get("tasks") or []
    schedules = state.get("schedules") or []
    return {
        "worker_aktif": sum(1 for t in tasks
                            if t.get("state") in ("running", "review")),
        "tugas_antre": sum(1 for t in tasks if t.get("state") == "queued"),
        "jadwal_aktif": sum(1 for s in schedules if s.get("enabled")),
        "jadwal_total": len(schedules),
    }


def flow_status(probe=True):
    """Status Mode Flow apa adanya; probe nyata lewat gateway backend."""
    state = load_state()
    mode = flow_mode(state)
    if probe:
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_v = pool.submit(_probe, "verity_mcp", "Verity MCP",
                              ENV_VERITY_URL, ENV_VERITY_TOKEN, state)
            f_s = pool.submit(_probe, "zero_cost_studio_mcp",
                              "Zero-Cost Studio MCP",
                              ENV_STUDIO_URL, ENV_STUDIO_TOKEN, state)
            verity, studio = f_v.result(), f_s.result()
    else:  # tanpa probe: hanya konfigurasi, status jujur NOT VERIFIED
        verity = _config_only("Verity MCP", ENV_VERITY_URL, ENV_VERITY_TOKEN)
        studio = _config_only("Zero-Cost Studio MCP",
                              ENV_STUDIO_URL, ENV_STUDIO_TOKEN)
    both_ok = bool(verity.get("ok") and studio.get("ok"))
    any_configured = bool(verity.get("configured") or studio.get("configured"))
    if both_ok:
        vps_status = "TERHUBUNG"
    elif not any_configured:
        vps_status = "BELUM TERHUBUNG"
    elif verity.get("ok") or studio.get("ok"):
        vps_status = "SEBAGIAN TERHUBUNG"
    else:
        vps_status = "MATI / GAGAL PROBE"
    premium_active = bool(mode == "flow" and both_ok)
    degradation = None
    if mode == "flow" and not both_ok:
        degradation = "partial_or_blocked"
    if probe:  # simpan ringkasan probe terakhir untuk label chat
        with state_lock():
            state = load_state()
            state["flow_last_probe"] = {"at": int(time.time()),
                                        "vps_status": vps_status,
                                        "both_ok": both_ok}
            save_state(state)
    counts = _local_counts(load_state())
    return {
        "ok": True,
        "feature": "Mode Flow (fitur premium RusaAi, bukan Google Flow)",
        "mode": mode,
        "mode_label": "Mode Flow (premium, VPS sendiri)" if mode == "flow"
                      else "Lokal (semua di PC ini)",
        "premium_active": premium_active,
        "degradation": degradation,
        "vps_status": vps_status,
        "vps_verified": both_ok,
        "detail": _detail(mode, vps_status, both_ok),
        "mcp": {"verity_mcp": verity, "zero_cost_studio_mcp": studio},
        "worker_load": {
            "vps": None,
            "vps_note": ("belum ada data beban worker VPS Mode Flow: endpoint "
                         "MCP tidak mengekspos beban worker; tidak dikarang"
                         if both_ok else
                         "belum ada data: VPS Mode Flow belum terhubung"),
            "lokal": counts,
            "lokal_note": "worker/jadwal lokal tetap jalan di PC ini",
        },
        "schedules_vps": [],
        "schedules_vps_note": ("belum ada daftar jadwal VPS Mode Flow yang "
                               "terbaca dari endpoint MCP; jadwal lokal "
                               "tetap di halaman Terjadwal"),
        "gateway": "backend lokal gerbang semua koneksi VPS; token dari "
                   "env tidak pernah dikirim ke browser",
        "env": [ENV_VERITY_URL, ENV_VERITY_TOKEN,
                ENV_STUDIO_URL, ENV_STUDIO_TOKEN],
        "purchase_note": "aplikasi tidak membeli VPS/biaya apa pun; "
                         "VPS Mode Flow disediakan dan dikonfigurasi pemilik",
    }


def _config_only(label, env_url, env_token):
    url = os.environ.get(env_url, "").strip()
    return {"label": label, "configured": bool(url),
            "auth_configured": bool(os.environ.get(env_token, "").strip()),
            "endpoint": endpoint_display(url) if url else None,
            "env_url": env_url, "env_token": env_token, "enabled": True,
            "ok": False, "status": "NOT VERIFIED", "tools": [],
            "tool_count": 0,
            "detail": "belum di-probe pada panggilan ini"}


def _detail(mode, vps_status, both_ok):
    if mode == "lokal":
        return ("Mode Lokal: semua di PC ini. Mode Flow (premium, VPS "
                "sendiri) belum aktif; status VPS Mode Flow saat ini: %s."
                % vps_status)
    if both_ok:
        return ("Mode Flow aktif: kedua MCP di VPS Mode Flow terhubung lewat "
                "gateway backend lokal.")
    return ("Mode Flow dipilih tetapi VPS Mode Flow %s — premium BELUM aktif "
            "(partial_or_blocked). Yang menunggu VPS: Verity MCP + "
            "Zero-Cost Studio MCP + worker berat + jadwal di VPS Mode Flow. "
            "Pekerjaan lokal (chat, worker, jadwal) tetap jalan; "
            "kembali ke Lokal kapan saja." % vps_status.lower())


def flow_chat_label():
    """Label Mode Flow untuk jawaban chat, tanpa probe baru."""
    state = load_state()
    mode = flow_mode(state)
    last = state.get("flow_last_probe") or {}
    fresh = bool(last.get("at")) and (time.time() - last["at"] <= 120)
    both_ok = bool(last.get("both_ok")) and fresh
    return {"mode": mode,
            "vps_status": (last.get("vps_status") if fresh else None) or "NOT VERIFIED",
            "premium_active": bool(mode == "flow" and both_ok),
            "degradation": ("partial_or_blocked"
                            if mode == "flow" and not both_ok else None)}
