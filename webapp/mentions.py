"""Mention @ di composer RusaAi (v1.7.0): agent/plugin/skill.

Ketik @ membuka pemilih berkelompok Agent AI, Plugin MCP (layanan
terpisah VPS), Skill, dengan status jujur. Saat kirim, orchestrator
benar-benar memanggil yang di-mention dalam batas izin: agent lewat
task engine, plugin lewat gateway backend bila terhubung, skill
aktif tercatat diterapkan. Belum terhubung/nonaktif = BLOCKED
beralasan, tidak pura-pura dipanggil. Agent proyek hanya muncul dan
bisa dipanggil di proyeknya. Audit panggilan tercatat di state.
"""
import os
import time

from .features import (load_state, plugin_enabled, public_skills,
                       save_state, state_locked)
from .remote_mcp import (ENV_STUDIO_TOKEN, ENV_STUDIO_URL, ENV_VERITY_TOKEN,
                         ENV_VERITY_URL, RemoteMcpClient, RemoteMcpError,
                         probe_remote)

PLUGINS = (("verity_mcp", "Verity MCP", ENV_VERITY_URL, ENV_VERITY_TOKEN,
            "verity_health"),
           ("zero_cost_studio_mcp", "Zero-Cost Studio MCP",
            ENV_STUDIO_URL, ENV_STUDIO_TOKEN, "policy_evaluate"))


def catalog(query="", project_id=None):
    state = load_state()
    q = (query or "").casefold().strip()
    groups = {"agent": [], "plugin": [], "skill": []}
    orch = state.get("orchestrator") or {}
    for w in orch.get("workers") or []:
        if not isinstance(w, dict) or not w.get("id"):
            continue
        if w.get("archived"):
            continue
        groups["agent"].append({
            "kind": "agent", "id": w["id"], "name": w["name"],
            "detail": "worker umum · " + str(w.get("role") or ""),
            "status": "siap"})
    if project_id:
        p = next((x for x in state.get("projects") or []
                  if x.get("id") == project_id), None)
        for a in (p or {}).get("agents") or []:
            groups["agent"].append({
                "kind": "agent_proyek", "id": a["id"], "name": a["name"],
                "detail": "agent proyek ini · " + str(a.get("role") or ""),
                "status": "siap" if a.get("enabled", True) else "nonaktif"})
    for pid, label, env_url, env_token, _tool in PLUGINS:
        configured = bool(os.environ.get(env_url, "").strip())
        enabled = plugin_enabled(pid, state)
        groups["plugin"].append({
            "kind": "plugin", "id": pid, "name": label,
            "detail": "Plugin MCP layanan terpisah di VPS",
            "status": ("nonaktif" if not enabled else
                       "terkonfigurasi" if configured
                       else "belum terhubung NOT VERIFIED")})
    for s in public_skills():
        groups["skill"].append({
            "kind": "skill", "id": s["id"], "name": s["name"],
            "detail": "skill lokal · " + s["source"],
            "status": "siap" if s["enabled"] else "nonaktif"})
    if q:
        for k in groups:
            groups[k] = [i for i in groups[k]
                         if q in i["name"].casefold()
                         or q in i["detail"].casefold()][:20]
    else:
        for k in groups:
            groups[k] = groups[k][:20]
    return {"ok": True, "groups": groups,
            "note": "agent proyek hanya di proyeknya; plugin belum "
                    "terhubung/nonaktif akan BLOCKED beralasan"}


@state_locked
def _audit(entry):
    state = load_state()
    log = state.setdefault("mention_audit", [])
    log.append({"at": int(time.time()), **entry})
    state["mention_audit"] = log[-200:]
    save_state(state)
    return entry


def resolve_mentions(mentions, message, project_id=None, processor=None):
    """Panggil mention dalam batas izin; kembalikan audit per mention."""
    if mentions is None:
        return []
    if not isinstance(mentions, list) or len(mentions) > 10:
        raise ValueError("mentions harus daftar maks 10")
    results = []
    for m in mentions:
        if not isinstance(m, dict):
            raise ValueError("mention harus objek")
        kind, mid = m.get("kind"), m.get("id")
        if kind == "agent":
            results.append(_call_worker(mid, message, processor))
        elif kind == "agent_proyek":
            results.append(_call_project_agent(mid, message, project_id))
        elif kind == "plugin":
            results.append(_call_plugin(mid, message))
        elif kind == "skill":
            results.append(_call_skill(mid))
        else:
            raise ValueError("jenis mention tidak valid")
    return results


def _call_worker(wid, message, processor):
    from . import workers as workers_mod
    try:
        assigned = workers_mod.assign_task(wid, message)
        task = assigned.get("task") or {}
        result = {"kind": "agent", "id": wid, "name": task.get("owner"),
                  "status": task.get("state"),
                  "detail": "tugas tercatat di task engine: "
                            + str(task.get("id"))}
        if processor and task.get("state") == "queued":
            result["detail"] += ("; antre transparan (%s), naik dan "
                                 "bisa diproses saat syarat terpenuhi"
                                 % task.get("waiting_for"))
        elif processor and task.get("state") == "running":
            processed = workers_mod.process_task(task["id"], processor)
            result["status"] = (processed.get("task") or {}).get(
                "state", result["status"])
            result["detail"] += ("; antre inferensi transparan"
                                 if processed.get("inference_queued")
                                 else "; diproses, handoff menunggu "
                                      "QC terpisah")
    except Exception as e:
        result = {"kind": "agent", "id": wid, "status": "BLOCKED",
                  "detail": str(e)[:200]}
    return _audit(result)


def _call_project_agent(aid, message, project_id):
    if not project_id:
        return _audit({"kind": "agent_proyek", "id": aid,
                       "status": "BLOCKED",
                       "detail": "agent proyek hanya bisa dipanggil "
                                 "di proyeknya"})
    from . import projects as projects_mod
    try:
        r = projects_mod.assign_agent(project_id, aid, message)
        result = {"kind": "agent_proyek", "id": aid,
                  "name": (r.get("agent") or {}).get("name"),
                  "status": r.get("status"),
                  "detail": r.get("detail") or
                  "hasil tercatat menyebut sumber, menunggu QC terpisah"}
    except Exception as e:
        result = {"kind": "agent_proyek", "id": aid, "status": "BLOCKED",
                  "detail": str(e)[:200]}
    return _audit(result)


def _call_plugin(pid, message):
    spec = next((x for x in PLUGINS if x[0] == pid), None)
    if spec is None:
        return _audit({"kind": "plugin", "id": pid, "status": "BLOCKED",
                       "detail": "plugin tidak dikenal"})
    _pid, label, env_url, env_token, tool = spec
    if not plugin_enabled(pid):
        return _audit({"kind": "plugin", "id": pid, "name": label,
                       "status": "BLOCKED",
                       "detail": "plugin nonaktif di UI; tidak dipanggil"})
    probe = probe_remote(label, env_url, env_token)
    if not probe.get("ok"):
        return _audit({"kind": "plugin", "id": pid, "name": label,
                       "status": "BLOCKED",
                       "detail": "belum terhubung: " + str(probe.get("detail"))})
    try:
        client = RemoteMcpClient(os.environ[env_url].strip(),
                                 os.environ.get(env_token, "").strip())
        client.initialize()
        args = {"tool": "verity_health", "args": {}} \
            if tool == "policy_evaluate" else {}
        out = client.call_tool(tool, args)
        result = {"kind": "plugin", "id": pid, "name": label,
                  "status": "TERPANGGIL",
                  "detail": "tool %s lewat gateway backend: %s"
                            % (tool, str(out)[:200])}
    except RemoteMcpError as e:
        result = {"kind": "plugin", "id": pid, "name": label,
                  "status": "BLOCKED", "detail": str(e)[:200]}
    return _audit(result)


def _call_skill(sid):
    skill = next((s for s in public_skills() if s["id"] == sid), None)
    if skill is None:
        return _audit({"kind": "skill", "id": sid, "status": "BLOCKED",
                       "detail": "skill tidak ditemukan"})
    if not skill["enabled"]:
        return _audit({"kind": "skill", "id": sid, "name": skill["name"],
                       "status": "BLOCKED",
                       "detail": "skill nonaktif (preferensi lokal); "
                                 "tidak diterapkan"})
    return _audit({"kind": "skill", "id": sid, "name": skill["name"],
                   "status": "DITERAPKAN",
                   "detail": "skill aktif tercatat sebagai konteks/"
                             "preferensi pesan ini"})
