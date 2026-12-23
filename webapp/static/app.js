"use strict";
const $ = (id) => document.getElementById(id);

async function api(path, options) {
  options = options || {};
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), 20000);
  const signal = options.signal && AbortSignal.any
    ? AbortSignal.any([options.signal, timeout.signal])
    : (options.signal || timeout.signal);
  try {
    const res = await fetch(path, { ...options, signal });
    const data = await res.json().catch(() => ({ ok: false, error: "respons bukan JSON" }));
    if (!res.ok && data.ok === undefined) data.ok = false;
    return data;
  } catch (e) {
    if (options.signal && options.signal.aborted)
      return { ok: false, aborted: true, error: "dibatalkan pengguna" };
    return { ok: false, error: "server lokal tidak menjawab ("
      + (e.name === "AbortError" ? "timeout 20 detik" : e.message)
      + "); periksa aplikasi RusaAi masih berjalan, lalu coba lagi" };
  } finally { clearTimeout(timer); }
}
async function busy(btn, fn) {
  if (!btn || btn.disabled) return;
  const label = btn.textContent;
  btn.disabled = true; btn.setAttribute("aria-busy", "true");
  btn.dataset.busy = "1";
  btn.textContent = "Memproses…";
  try { return await fn(); }
  finally {
    delete btn.dataset.busy;
    btn.disabled = false; btn.removeAttribute("aria-busy");
    btn.textContent = label;
    if (btn.id === "btn-assign") syncAssign();
    if (btn.id === "btn-project-send") syncProjectSend();
  }
}
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; }
  catch (e) {
    const ta = document.createElement("textarea");
    ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
    ta.remove(); return ok;
  }
}
function post(path, body, signal) {
  return api(path, { method: "POST", headers: { "Content-Type": "application/json" },
                     body: JSON.stringify(body), signal });
}
function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (tag === "button") n.type = "button";
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}
function checkItem(ok, name, detail, warn) {
  const li = el("li");
  li.appendChild(el("span", "dot " + (ok ? "ok" : (warn ? "warn" : "bad"))));
  li.appendChild(el("span", "name", name));
  if (detail) li.appendChild(el("span", "detail", detail));
  return li;
}
function setBadge(cardId, ok, label, warn) {
  const b = document.querySelector("#" + cardId + " [data-badge]");
  b.className = "badge " + (ok ? "ok" : (warn ? "warn" : "bad"));
  b.textContent = label;
}
function setPill(id, text, state) {
  const pill = $(id);
  pill.querySelector(".st-text").textContent = text;
  pill.querySelector(".dot").className = "dot" + (state ? " " + state : "");
}
function stateOf(status) {
  if (["SEHAT", "TERHUBUNG", "TERSEDIA", "SIAP"].includes(status)) return "ok";
  if (!status || status === "?" || status.includes("NOT VERIFIED") ||
      status.includes("BLOCKED") || status.includes("PERLU")) return "warn";
  return "bad";
}
function showResult(id, verdict, cls, lines) {
  const box = $(id);
  box.replaceChildren(el("p", "verdict " + cls, verdict));
  for (const [k, v] of lines) {
    const p = el("p");
    p.appendChild(el("b", "", k + ": "));
    p.appendChild(document.createTextNode(String(v)));
    box.appendChild(p);
  }
  box.classList.add("show");
}

async function loadHealth() {
  const btn = $("btn-refresh");
  btn.disabled = true;
  try {
    const h = await api("/api/health");
    $("bundle-version").textContent = "bundle " + (h.bundle_version || "?") +
      " · aplikasi v" + h.app_version;
    const rusaStatus = h.rusaai && h.rusaai.ok ? "SEHAT" : "PERLU PERHATIAN";
    const verityStatus = (h.deployment && h.deployment.verity_mcp && h.deployment.verity_mcp.status) || "?";
    const studioStatus = (h.deployment && h.deployment.zero_cost_studio_mcp && h.deployment.zero_cost_studio_mcp.status) || "?";
    const modelStatus = (h.model_local && h.model_local.status) || "NOT VERIFIED";
    const bigStatus = (h.big_model && h.big_model.status) || "BLOCKED_NEEDS_BIG_MODEL";
    setPill("pill-rusaai", "RusaAi lokal: " + rusaStatus, stateOf(rusaStatus));
    setPill("pill-verity", "Verity MCP (terpisah, VPS): " + verityStatus, stateOf(verityStatus));
    setPill("pill-studio", "Studio MCP (terpisah, VPS): " + studioStatus, stateOf(studioStatus));
    const flowLbl = h.flow || {};
    setPill("pill-flow", "Mode Flow (premium RusaAi): mode " + (flowLbl.mode || "lokal") +
      " · VPS " + (flowLbl.vps_status || "NOT VERIFIED") +
      (flowLbl.degradation ? " · " + flowLbl.degradation : ""),
      flowLbl.premium_active ? "ok" : "warn");
    setPill("pill-model", "Model lokal: " + modelStatus, stateOf(modelStatus));
    const manualProviders = (h.big_model_manual && h.big_model_manual.providers) || [];
    if (manualProviders.length) bigManualProviders = manualProviders;
    const manualSel = manualProviders.find((x) => x.id === bigProvider());
    setPill("pill-big", "Reasoning model besar: " + bigStatus +
      (h.big_model && h.big_model.model ? " (" + h.big_model.model + ")" : "") +
      (manualSel ? " · " + manualSel.label + " manual tanpa API: " + manualSel.status_label : ""),
      manualSel && manualSel.status === "impor_manual_terbukti" ? "ok" : stateOf(bigStatus));

    const rusaChecks = document.querySelector("#card-rusaai [data-checks]");
    rusaChecks.replaceChildren();
    if (h.rusaai && h.rusaai.doctor) {
      for (const c of h.rusaai.doctor.checks)
        rusaChecks.appendChild(checkItem(c.ok, c.name, c.detail, true));
      setBadge("card-rusaai", h.rusaai.ok,
               h.rusaai.ok ? "SEHAT" : "PERLU PERHATIAN", !h.rusaai.ok);
    } else {
      rusaChecks.appendChild(checkItem(false, "doctor", (h.rusaai || {}).error || "gagal"));
      setBadge("card-rusaai", false, "GAGAL");
    }

    for (const [cardId, remote] of [["card-verity-remote", h.deployment && h.deployment.verity_mcp],
                                    ["card-studio-remote", h.deployment && h.deployment.zero_cost_studio_mcp]]) {
      const checks = document.querySelector("#" + cardId + " [data-checks]");
      checks.replaceChildren();
      if (!remote) {
        checks.appendChild(checkItem(false, "status", "tidak ada data deployment"));
        setBadge(cardId, false, "GAGAL");
        continue;
      }
      checks.appendChild(checkItem(remote.configured, "endpoint",
        remote.configured ? remote.endpoint : "belum terkonfigurasi (" + remote.env_url + ")",
        !remote.configured));
      checks.appendChild(checkItem(remote.auth_configured, "autentikasi",
        remote.auth_configured ? "token dari env (" + remote.env_token + ")" : "token env belum diisi",
        !remote.auth_configured));
      if (remote.ok) {
        checks.appendChild(checkItem(true, "probe MCP",
          remote.status + " · " + remote.tool_count + " tool · " + remote.latency_ms + " ms"));
        checks.appendChild(checkItem(true, "tool remote", remote.tools.join(", ")));
      } else {
        checks.appendChild(checkItem(false, "probe MCP", remote.status + " — " + (remote.detail || ""), true));
      }
      setBadge(cardId, remote.ok, remote.status, !remote.ok);
    }

    const studioChecks = document.querySelector("#card-studio [data-checks]");
    studioChecks.replaceChildren();
    if (h.zero_cost_studio && h.zero_cost_studio.server) {
      const s = h.zero_cost_studio;
      studioChecks.appendChild(checkItem(s.ok, s.server.name, "v" + s.server.version));
      studioChecks.appendChild(checkItem(s.cost === 0, "biaya", "Rp" + s.cost));
      studioChecks.appendChild(checkItem(s.external_calls === 0, "panggilan keluar",
                                         String(s.external_calls)));
      setBadge("card-studio", s.ok, s.ok ? "SEHAT" : "GAGAL");
    } else {
      studioChecks.appendChild(checkItem(false, "studio_health",
                                         (h.zero_cost_studio || {}).error || "gagal"));
      setBadge("card-studio", false, "GAGAL");
    }

    const verityChecks = document.querySelector("#card-verity [data-checks]");
    verityChecks.replaceChildren();
    if (h.verity && h.verity.health) {
      const v = h.verity;
      verityChecks.appendChild(checkItem(v.health.status === "ok", "verity_health",
                                         v.health.status + " · uptime " + v.health.uptime_sec + " dtk"));
      verityChecks.appendChild(checkItem(v.tools.length === v.tools_expected, "tool MCP lokal",
                                         v.tools.length + "/" + v.tools_expected + ": " + v.tools.join(", ")));
      verityChecks.appendChild(checkItem(v.mcp_sse_listening, "server MCP SSE 127.0.0.1:" + v.mcp_sse_port,
                                         v.mcp_sse_listening ? "mendengarkan" : "tidak berjalan (opsional; dashboard memakai fungsi lokal)",
                                         !v.mcp_sse_listening));
      verityChecks.appendChild(checkItem(v.fastmcp_available, "SDK mcp (FastMCP)",
                                         v.fastmcp_available ? "tersedia" : "tidak terpasang (dashboard tetap jalan)",
                                         !v.fastmcp_available));
      setBadge("card-verity", v.ok, v.ok ? "SEHAT" : "GAGAL");
    } else {
      verityChecks.appendChild(checkItem(false, "verity_health", (h.verity || {}).error || "gagal"));
      setBadge("card-verity", false, "GAGAL");
    }
  } catch (e) {
    $("bundle-version").textContent = "gagal memuat status: " + e.message;
  } finally {
    btn.disabled = false;
  }
}

async function loadInfo() {
  try {
    const i = await api("/api/info");
    const list = $("info-list");
    list.replaceChildren(
      checkItem(true, "aplikasi", i.app.name + " v" + i.app.version),
      checkItem(true, "bundle", i.bundle_version || "?"),
      checkItem(true, "RusaAi", "v" + i.components.rusaai.version),
      checkItem(true, "Zero-Cost Studio", "v" + i.components.zero_cost_studio.version),
      checkItem(true, "Python", i.python),
      checkItem(true, "bind", i.bind + " (loopback saja)"),
      checkItem(true, "deployment", i.deployment ? i.deployment.mode : "?"),
      checkItem(true, "biaya", "Rp" + i.cost_idr + " · panggilan keluar: " + i.external_calls),
    );
    $("verity-pin-note").textContent =
      "Verity BI penuh ter-pin di commit " + (i.components.verity_bi_pin.commit || "?") +
      " dan tidak disalin ke bundle ini.";
  } catch (e) { /* status utama sudah dilaporkan loadHealth */ }
}

$("btn-refresh").addEventListener("click", () => {
  loadHealth(); loadInfo();
  if (!$("right-panel").hidden) loadRightPanel();
});

$("btn-route").addEventListener("click", async () => {
  const btn = $("btn-route"); btn.disabled = true;
  try {
    const r = await post("/api/route", { task: $("route-task").value,
                                         tool: $("route-tool").value || null });
    if (!r.decision) return showResult("route-result", "GAGAL", "bad", [["error", r.error || "?"]]);
    const d = r.decision;
    showResult("route-result",
      d.tier + " · " + (d.allowed ? "DIIZINKAN" : (d.requires_approval ? "PERLU PERSETUJUAN" : "DITOLAK")),
      d.allowed ? "ok" : (d.requires_approval ? "warn" : "bad"),
      [["sumber", r.source || "lokal"], ["rute", d.route], ["alasan", d.reason], ["rule", d.rule_id],
       ["policy", d.policy_decision || "—"], ["tool", d.tool || "—"], ["biaya", "Rp" + d.cost]]);
  } finally { btn.disabled = false; }
});

$("btn-policy").addEventListener("click", async () => {
  const btn = $("btn-policy"); btn.disabled = true;
  try {
    const args = {};
    if ($("policy-path").value.trim()) args.path = $("policy-path").value.trim();
    if ($("policy-query").value.trim()) args.query = $("policy-query").value.trim();
    const r = await post("/api/policy", { tool: $("policy-tool").value, args });
    if (!r.policy) return showResult("policy-result", "GAGAL", "bad", [["error", r.error || "?"]]);
    const p = r.policy;
    showResult("policy-result", p.decision,
      p.decision === "ALLOW" ? "ok" : (p.decision === "REQUIRE_APPROVAL" ? "warn" : "bad"),
      [["sumber", r.source || "lokal (uji)"], ["tool", p.tool], ["alasan", p.reason], ["rule", p.rule_id], ["biaya", "Rp" + r.cost]]);
  } finally { btn.disabled = false; }
});

$("btn-policy-remote").addEventListener("click", async () => {
  const btn = $("btn-policy-remote"); btn.disabled = true;
  try {
    const args = {};
    if ($("policy-path").value.trim()) args.path = $("policy-path").value.trim();
    if ($("policy-query").value.trim()) args.query = $("policy-query").value.trim();
    const r = await post("/api/policy-remote", { tool: $("policy-tool").value, args });
    if (!r.policy)
      return showResult("policy-result", r.status || "GAGAL", "warn",
        [["sumber", r.source || "remote VPS"], ["detail", r.detail || r.error || "?"]]);
    const p = r.policy;
    showResult("policy-result", p.decision,
      p.decision === "ALLOW" ? "ok" : (p.decision === "REQUIRE_APPROVAL" ? "warn" : "bad"),
      [["sumber", r.source || "remote VPS"], ["tool", p.tool], ["alasan", p.reason],
       ["rule", p.rule_id], ["biaya", "Rp" + r.cost]]);
  } finally { btn.disabled = false; }
});

$("btn-manifest").addEventListener("click", async () => {
  const btn = $("btn-manifest"); btn.disabled = true;
  try {
    const r = await api("/api/manifest");
    if (r.error && r.checked === undefined)
      return showResult("manifest-result", "GAGAL", "bad", [["error", r.error]]);
    showResult("manifest-result", r.ok ? "MANIFEST COCOK" : "MANIFEST TIDAK COCOK",
      r.ok ? "ok" : "warn",
      [["sumber", r.source || "lokal (uji)"], ["file terperiksa", r.checked],
       ["masalah", (r.bad && r.bad.length) ? r.bad.join(", ") : "tidak ada"],
       ["catatan", r.ok ? "semua hash cocok" :
         "di bundle pengembangan, file yang berubah belum ter-commit memang tidak cocok — ini dilaporkan apa adanya"],
       ["biaya", "Rp" + r.cost]]);
  } catch (e) { showResult("manifest-result", "GAGAL", "bad",
    [["error", e.message]]); } finally { btn.disabled = false; }
});

$("btn-cost").addEventListener("click", async () => {
  const btn = $("btn-cost"); btn.disabled = true;
  try {
    const r = await api("/api/cost");
    showResult("manifest-result", "Rp" + r.cost, "ok",
      [["sumber", r.source || "lokal (uji)"], ["mata uang", r.currency], ["panggilan keluar", r.external_calls],
       ["API berbayar", (r.paid_apis || []).length ? r.paid_apis.join(", ") : "tidak ada"],
       ["catatan", r.note || ""]]);
  } catch (e) { showResult("manifest-result", "GAGAL", "bad",
    [["error", e.message]]); } finally { btn.disabled = false; }
});

$("btn-eval").addEventListener("click", async () => {
  const btn = $("btn-eval"); btn.disabled = true;
  try {
    const r = await post("/api/eval120", {});
    showResult("manifest-result", r.passed + "/" + r.total + " LULOS",
      r.ok ? "ok" : "bad",
      [["sumber", r.source || "lokal (uji)"], ["kasus gagal", (r.failures || []).length
          ? r.failures.map(f => f.task + " → " + f.tier).join("; ") : "tidak ada"],
       ["biaya", "Rp" + r.cost]]);
  } finally { btn.disabled = false; }
});

loadHealth();
loadInfo();

const PANELS = ["chat", "dashboard", "plugin", "skill", "flow", "template",
                "proyek", "schedule", "menu"];
function showTab(name) {
  if (!PANELS.includes(name)) name = "chat";
  for (const panel of PANELS) $("tab-" + panel).hidden = panel !== name;
  for (const b of document.querySelectorAll(".tabs [data-tab]"))
    b.setAttribute("aria-selected", String(b.dataset.tab === name));
  for (const b of document.querySelectorAll(".bottom-nav [data-nav]")) {
    if (b.dataset.nav === name) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  }
  if (name === "plugin") loadPlugins();
  if (name === "flow") loadFlow();
  if (name === "template") loadTemplates();
  if (name === "proyek") loadProjects();
  if (name === "skill") loadSkills();
  if (name === "schedule") loadSchedules();
  if (name === "dashboard") { loadHealth(); loadInfo(); }
}
for (const btn of document.querySelectorAll(".tabs [data-tab]"))
  btn.addEventListener("click", () => showTab(btn.dataset.tab));

const CHAT_KEY = "rusaai-webapp-chats-v1";
let chats = [];
try { chats = JSON.parse(localStorage.getItem(CHAT_KEY) || "[]"); } catch (e) { chats = []; }
if (!Array.isArray(chats)) chats = [];
let activeChat = chats.length ? chats[0].id : null;
function saveChats() { try { localStorage.setItem(CHAT_KEY, JSON.stringify(chats.slice(0, 50))); } catch (e) {} }
function newChat() {
  const c = { id: "c" + Date.now(), title: "Percakapan baru", messages: [] };
  chats.unshift(c); activeChat = c.id; shownCount = MSG_PAGE; saveChats(); showOrchestrator(); renderChats(); closeSidebarMobile();
}
function currentChat() {
  let c = chats.find(x => x.id === activeChat);
  if (!c) { newChat(); c = chats[0]; }
  return c;
}
const MSG_PAGE = 30;
let shownCount = MSG_PAGE;
function renderHistory() {
  const list = $("chat-history");
  const frag = document.createDocumentFragment();
  const q = ($("history-search").value || "").toLowerCase().trim();
  const visible = q ? chats.filter(c => c.title.toLowerCase().includes(q) ||
    c.messages.some(m => m.text.toLowerCase().includes(q))) : chats;
  if (!chats.length) frag.appendChild(el("li", "history-empty", "Belum ada percakapan."));
  else if (!visible.length) frag.appendChild(el("li", "history-empty",
    "Tidak ada percakapan yang cocok dengan pencarian."));
  for (const c of visible) {
    const li = el("li");
    const pick = el("button", "pick" + (c.id === activeChat ? " active" : ""), c.title);
    pick.type = "button"; pick.title = c.title;
    pick.addEventListener("click", () => {
      activeChat = c.id; shownCount = MSG_PAGE; showOrchestrator(); renderHistory(); renderMessages(); closeSidebarMobile();
    });
    const del = el("button", "del", "Hapus"); del.type = "button";
    del.setAttribute("aria-label", "Hapus percakapan " + c.title);
    del.addEventListener("click", () => {
      chats = chats.filter(x => x.id !== c.id);
      if (activeChat === c.id) { activeChat = chats.length ? chats[0].id : null; shownCount = MSG_PAGE; }
      saveChats(); renderHistory(); renderMessages();
    });
    li.append(pick, del); frag.appendChild(li);
  }
  list.replaceChildren(frag);
}
function emptyNode() {
  const d = el("div", "empty");
  d.appendChild(el("h3", "", "Hai, Tuan Muda"));
  d.appendChild(el("p", "greet-sub", "Kita mulai dari mana?"));
  d.appendChild(el("p", "", "Saya RusaAi lokal (orchestrator): tugas dinilai routing T0–T4 + policy nyata, bisa ditugaskan ke worker sub-chat. MCP layanan terpisah di VPS; saya tetap jalan lokal walau MCP mati."));
  const sug = el("div", "suggestions");
  for (const [title, desc, text] of [
      ["Cek health komponen", "Status RusaAi lokal + MCP VPS apa adanya", "cek health komponen"],
      ["Tugaskan ke worker Produksi", "Handoff berbukti, wajib QC terpisah", "tugaskan Produksi: cek health komponen"],
      ["Analisis arsitektur", "Routing keamanan dinilai tier + policy", "analisis arsitektur routing keamanan"]]) {
    const b = el("button"); b.type = "button";
    b.append(el("b", "", title), el("span", "", desc));
    b.addEventListener("click", () => { $("chat-text").value = text; syncComposer(); $("chat-text").focus(); });
    sug.appendChild(b);
  }
  d.appendChild(sug);
  return d;
}
function renderMessages() {
  const box = $("chat-messages");
  const c = chats.find(x => x.id === activeChat);
  if (!c || !c.messages.length) { box.replaceChildren(emptyNode()); return; }
  const frag = document.createDocumentFragment();
  const start = Math.max(0, c.messages.length - shownCount);
  if (start > 0) {
    const more = el("button", "load-older",
      "Muat " + Math.min(MSG_PAGE, start) + " pesan lebih lama (" + start + " tersembunyi)");
    more.type = "button";
    more.addEventListener("click", () => {
      const prevHeight = box.scrollHeight;
      shownCount += MSG_PAGE; renderMessages();
      box.scrollTop += box.scrollHeight - prevHeight;
    });
    frag.appendChild(more);
  }
  for (let i = start; i < c.messages.length; i++)
    frag.appendChild(msgNode(c.messages[i].role, c.messages[i].text, c.messages[i].meta));
  box.replaceChildren(frag);
  box.scrollTop = box.scrollHeight;
}
function appendMessage(role, text, meta) {
  const box = $("chat-messages");
  const empty = box.querySelector(".empty");
  if (empty) empty.remove();
  box.appendChild(msgNode(role, text, meta));
  box.scrollTop = box.scrollHeight;
}
function renderChats() { renderHistory(); renderMessages(); }

function bodyNode(text) {
  const wrap = el("div", "body");
  const lines = String(text).split("\n");
  let i = 0;
  while (i < lines.length) {
    if (/^\s*\|.*\|\s*$/.test(lines[i]) && i + 1 < lines.length &&
        /^\s*\|[\s:|-]+\|\s*$/.test(lines[i + 1])) {
      const table = document.createElement("table");
      const cells = (line) => line.trim().replace(/^\||\|$/g, "")
        .split("|").map(s => s.trim());
      const head = document.createElement("tr");
      for (const c of cells(lines[i])) head.appendChild(el("th", "", c));
      table.appendChild(head); i += 2;
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) {
        const tr = document.createElement("tr");
        for (const c of cells(lines[i])) tr.appendChild(el("td", "", c));
        table.appendChild(tr); i++;
      }
      wrap.appendChild(table);
    } else {
      const buf = [];
      while (i < lines.length && !/^\s*\|.*\|\s*$/.test(lines[i]))
        buf.push(lines[i++]);
      if (buf.join("").trim()) wrap.appendChild(el("p", "", buf.join("\n")));
    }
  }
  return wrap;
}
function answerActions(text) {
  const row = el("div", "answer-actions");
  const copy = el("button", "", "Salin"); copy.type = "button";
  copy.addEventListener("click", async () => {
    copy.textContent = await copyText(text) ? "Tersalin" : "Gagal menyalin";
    setTimeout(() => { copy.textContent = "Salin"; }, 1600);
  });
  row.appendChild(copy);
  const key = "rusaai-feedback:" + text.slice(0, 80);
  for (const [label, val] of [["Suka (lokal)", "suka"],
                              ["Tidak suka (lokal)", "tidak-suka"]]) {
    const b = el("button", "", label); b.type = "button";
    const on = localStorage.getItem(key) === val;
    b.classList.toggle("on", on);
    b.setAttribute("aria-pressed", String(on));
    b.title = "Feedback tersimpan lokal di browser ini saja";
    b.addEventListener("click", () => {
      const nowOn = localStorage.getItem(key) !== val;
      if (nowOn) localStorage.setItem(key, val);
      else localStorage.removeItem(key);
      for (const x of row.querySelectorAll("[aria-pressed]")) {
        x.classList.remove("on"); x.setAttribute("aria-pressed", "false");
      }
      b.classList.toggle("on", nowOn);
      b.setAttribute("aria-pressed", String(nowOn));
    });
    row.appendChild(b);
  }
  const share = el("button", "", "Bagikan"); share.type = "button";
  share.addEventListener("click", async () => {
    if (navigator.share) { try { await navigator.share({ text }); } catch (e) {} }
    else {
      share.textContent = await copyText(text) ? "Tersalin" : "Gagal";
      setTimeout(() => { share.textContent = "Bagikan"; }, 1600);
    }
  });
  row.appendChild(share);
  const dl = el("button", "", "Unduh"); dl.type = "button";
  dl.setAttribute("aria-label", "Unduh jawaban sebagai berkas teks");
  dl.addEventListener("click", () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    const a = document.createElement("a");
    a.href = url; a.download = "jawaban-rusaai.txt"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  row.appendChild(dl);
  const moreBtn = el("button", "", "Lainnya"); moreBtn.type = "button";
  moreBtn.setAttribute("aria-haspopup", "menu");
  moreBtn.setAttribute("aria-expanded", "false");
  const menu = el("div", "answer-menu"); menu.hidden = true;
  menu.setAttribute("role", "menu");
  for (const [label, fn] of [["Salin jawaban", () => copy.click()],
                             ["Unduh jawaban (.txt)", () => dl.click()],
                             ["Bagikan jawaban", () => share.click()]]) {
    const item = el("button", "", label); item.type = "button";
    item.setAttribute("role", "menuitem");
    item.addEventListener("click", () => { menu.hidden = true;
      moreBtn.setAttribute("aria-expanded", "false"); fn(); });
    menu.appendChild(item);
  }
  moreBtn.addEventListener("click", () => {
    menu.hidden = !menu.hidden;
    moreBtn.setAttribute("aria-expanded", String(!menu.hidden));
  });
  row.append(moreBtn, menu);
  return row;
}
function msgNode(role, text, meta) {
  const d = el("div", "msg " + role);
  d.appendChild(el("p", "who", role === "user" ? "Anda" : "RusaAi (lokal, deterministik)"));
  d.appendChild(bodyNode(text));
  if (role === "assistant") d.appendChild(answerActions(text));
  if (meta) {
    const chips = el("div", "chips");
    const cls = meta.verdict === "DIIZINKAN" ? "ok" : (meta.verdict === "DITOLAK" ? "bad" : "warn");
    for (const [label, c] of [[meta.tier, ""], [meta.verdict, cls],
        ["rule " + meta.rule_id, ""], [meta.tool ? "tool " + meta.tool : "tanpa tool", ""],
        ["policy " + (meta.policy_decision || "—"), ""],
        ["jalur " + (meta.jalur || "lokal") + (meta.reasoning_level ? " · " + meta.reasoning_level : ""), ""],
        ["reasoning " + (meta.reasoning_status || "completed_local"),
         meta.reasoning_status === "BLOCKED_NEEDS_BIG_MODEL" ? "warn" : ""],
        ["plugin aktif " + meta.plugins_active, ""],
        ["skill aktif " + meta.skills_active + "/" + meta.skills_total, ""]])
      chips.appendChild(el("span", "chip " + c, label));
    d.appendChild(chips);
  }
  return d;
}
let chatAbort = null;
async function sendChat() {
  if (chatAbort) return;
  const text = $("chat-text").value.trim();
  if (!text) return;
  const assignMatch = text.match(/^tugaskan\s+([^:]{1,64}):\s*(.+)$/is);
  if (assignMatch) {
    $("chat-text").value = ""; syncComposer();
    await assignByName(assignMatch[1].trim(), assignMatch[2].trim());
    return;
  }
  const c = currentChat();
  let sentText = text;
  if (attachedName && attachedAnalysis && attachedAnalysis.ok) {
    sentText = (text + "\n[Lampiran " + attachedAnalysis.status_label +
      ": " + attachedName + " (" + attachedAnalysis.analysis.kind +
      ", " + attachedAnalysis.analysis.char_count + " karakter)]\n" +
      attachedAnalysis.analysis.preview.slice(0, 1200)).slice(0, 2000);
  } else if (attachedName) {
    sentText = text + "\n[Lampiran lokal: " + attachedName +
      " — tidak didukung analisis teks, isinya TIDAK dianalisis model]";
  }
  c.messages.push({ role: "user", text: sentText });
  if (c.title === "Percakapan baru") c.title = text.slice(0, 48);
  $("chat-text").value = ""; syncComposer(); saveChats(); renderHistory(); appendMessage("user", sentText, null); clearAttachment();
  const btn = $("btn-send"); btn.disabled = true;
  chatAbort = new AbortController();
  $("btn-stop").hidden = false;
  $("processing-note").hidden = false;
  try {
    const r = await post("/api/chat", { mentions: takeMentions("chat"), message: sentText, mode: $("chat-mode").value, reasoning_level: reasoningLevel(), jalur: reasoningLevel() === "lokal" ? "lokal" : "finishing" }, chatAbort.signal);
    const answer = r.aborted
      ? "Dibatalkan pengguna: berhenti menunggu jawaban. Panggilan yang sudah jalan di server lokal mungkin tetap selesai di server, tetapi hasilnya tidak ditampilkan dan tidak dicatat sebagai jawaban."
      : r.answer || ("Gagal: " + (r.error || "tidak diketahui"));
    c.messages.push({ role: "assistant", text: answer, meta: r.meta || null });
    appendMessage("assistant", answer, r.meta || null);
  } catch (e) {
    const fail = e.name === "AbortError"
      ? "Dibatalkan pengguna: berhenti menunggu jawaban. Panggilan yang sudah jalan di server lokal mungkin tetap selesai di server, tetapi hasilnya tidak ditampilkan dan tidak dicatat sebagai jawaban."
      : "Gagal menghubungi server lokal: " + e.message;
    c.messages.push({ role: "assistant", text: fail });
    appendMessage("assistant", fail, null);
  } finally {
    chatAbort = null;
    $("btn-stop").hidden = true;
    $("processing-note").hidden = true;
    syncComposer(); saveChats();
  }
}
function syncComposer() {
  const ta = $("chat-text");
  ta.style.height = "auto";
  ta.style.height = Math.min(160, ta.scrollHeight) + "px";
  $("btn-send").disabled = !ta.value.trim() || !!chatAbort;
  $("btn-send").title = chatAbort ? "Menunggu jawaban; pakai Berhenti untuk membatalkan"
    : ta.value.trim() ? "Kirim pesan" : "Isi pesan dulu untuk mengaktifkan Kirim";
}
$("btn-new-chat").addEventListener("click", newChat);
$("btn-send").addEventListener("click", sendChat);
$("btn-stop").addEventListener("click", () => { if (chatAbort) chatAbort.abort(); });
$("chat-text").addEventListener("input", syncComposer);
$("chat-text").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && $("mention-picker").hidden) {
    e.preventDefault(); sendChat();
  }
});
$("history-search").addEventListener("input", renderHistory);
$("btn-orchestrator").addEventListener("click", () => { goTab("chat"); showOrchestrator(); renderMessages(); });
$("btn-settings").addEventListener("click", () => {
  const panel = $("settings-panel");
  panel.hidden = !panel.hidden;
  $("btn-settings").setAttribute("aria-expanded", String(!panel.hidden));
});
$("btn-close-settings").addEventListener("click", () => {
  $("settings-panel").hidden = true;
  $("btn-settings").setAttribute("aria-expanded", "false");
});
$("btn-clear-history").addEventListener("click", () => {
  if (!confirm("Hapus semua riwayat chat lokal di browser ini?")) return;
  chats = []; activeChat = null; saveChats(); renderChats();
  $("settings-note").textContent = "Riwayat chat lokal dihapus.";
});
$("btn-clear-feedback").addEventListener("click", () => {
  let n = 0;
  for (const k of Object.keys(localStorage))
    if (k.startsWith("rusaai-feedback:")) { localStorage.removeItem(k); n++; }
  $("settings-note").textContent = n + " penilaian suka/tidak suka lokal dihapus.";
  renderMessages();
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  closeSidebarMobile();
  $("plus-menu").hidden = true;
  $("btn-plus").setAttribute("aria-expanded", "false");
  $("reasoning-menu").hidden = true;
  $("btn-reasoning").setAttribute("aria-expanded", "false");
  $("settings-panel").hidden = true;
  $("btn-settings").setAttribute("aria-expanded", "false");
});
document.addEventListener("click", (e) => {
  if (!$("settings-panel").hidden && !e.target.closest("#settings-panel") &&
      !e.target.closest("#btn-settings")) {
    $("settings-panel").hidden = true;
    $("btn-settings").setAttribute("aria-expanded", "false");
  }
});
renderChats(); syncComposer();

const chatLayout = $("tab-chat");
function closeSidebarMobile() {
  chatLayout.classList.remove("sidebar-open");
  $("sidebar-scrim").hidden = true;
  if (window.innerWidth <= 900) $("btn-sidebar").setAttribute("aria-expanded", "false");
}
$("btn-sidebar").addEventListener("click", () => {
  if (window.innerWidth <= 900) {
    const open = chatLayout.classList.toggle("sidebar-open");
    $("sidebar-scrim").hidden = !open;
    $("btn-sidebar").setAttribute("aria-expanded", String(open));
  } else {
    const collapsed = chatLayout.classList.toggle("sidebar-collapsed");
    $("btn-sidebar").setAttribute("aria-expanded", String(!collapsed));
  }
});
$("sidebar-scrim").addEventListener("click", closeSidebarMobile);
if (window.innerWidth <= 900) $("btn-sidebar").setAttribute("aria-expanded", "false");

async function loadPlugins() {
  const box = $("plugin-list"); box.replaceChildren(el("p", "hint", "Memuat status koneksi MCP…"));
  const r = await api("/api/plugins");
  box.replaceChildren();
  if (!r.plugins) { box.appendChild(el("p", "empty-note", "Gagal memuat plugin: " + (r.error || "?"))); return; }
  if (!r.plugins.length) { box.appendChild(el("p", "empty-note", "Belum ada koneksi Plugin MCP terdaftar.")); return; }
  const frag = document.createDocumentFragment();
  for (const p of r.plugins) {
    const card = el("article", "card");
    const head = el("header");
    head.appendChild(el("h3", "", p.name));
    const badge = el("span", "badge " + (p.status === "TERHUBUNG" || p.status === "TERSEDIA" ? "ok" : "warn"), p.status || "?");
    head.appendChild(badge); card.appendChild(head);
    card.appendChild(el("p", "role", p.kind));
    card.appendChild(el("p", "note", p.detail || ""));
    if (p.tools && p.tools.length)
      card.appendChild(el("p", "note", "Tool: " + p.tools.join(", ")));
    const row = el("div", "switch-row");
    row.appendChild(el("span", "", p.enabled ? "Koneksi aktif" : "Koneksi nonaktif"));
    const sw = document.createElement("input");
    sw.type = "checkbox"; sw.checked = p.enabled;
    sw.setAttribute("aria-label", "Aktifkan " + p.name);
    sw.addEventListener("change", async () => {
      sw.disabled = true;
      await post("/api/plugins/toggle", { id: p.id, enabled: sw.checked });
      loadPlugins(); loadHealth();
    });
    row.appendChild(sw); card.appendChild(row);
    frag.appendChild(card);
  }
  box.replaceChildren(frag);
}

let skillTimer = null;
let skillSeq = 0;
const SKILL_RENDER_LIMIT = 60;
async function loadSkills() {
  const seq = ++skillSeq;
  const q = encodeURIComponent($("skill-search").value.trim());
  const r = await api("/api/skills?q=" + q);
  if (seq !== skillSeq) return; // hasil pencarian lama dibuang
  const box = $("skill-list");
  if (!r.skills) {
    $("skill-count").textContent = "";
    box.replaceChildren(el("p", "empty-note", "Gagal memuat skill: " + (r.error || "?")));
    return;
  }
  const shown = r.skills.slice(0, SKILL_RENDER_LIMIT);
  $("skill-count").textContent = r.total + " skill nyata ditemukan" +
    (r.skills.length > shown.length
      ? " — menampilkan " + shown.length + " pertama, persempit pencarian untuk sisanya. " : ". ") +
    (r.note || "");
  if (!r.skills.length) {
    box.replaceChildren(el("p", "empty-note",
      "Tidak ada skill yang cocok. Coba kata kunci lain, atau periksa folder skill di mesin ini."));
    return;
  }
  const frag = document.createDocumentFragment();
  for (const s of shown) {
    const card = el("article", "card");
    const title = el("button", "linklike", s.name); title.type = "button";
    title.addEventListener("click", async () => {
      const d = await api("/api/skills/detail?id=" + encodeURIComponent(s.id));
      if (d.skill) {
        $("skill-detail").hidden = false;
        $("skill-detail-name").textContent = d.skill.name + " (" + d.skill.id + ")";
        $("skill-detail-body").textContent = d.skill.summary +
          (d.skill.truncated ? "\n\n…(dipotong)" : "");
        $("skill-detail").scrollIntoView();
      }
    });
    card.appendChild(title);
    card.appendChild(el("p", "role", s.description || "(tanpa deskripsi)"));
    card.appendChild(el("p", "note", "Sumber: " + s.source + " · " + s.id));
    const row = el("div", "switch-row");
    row.appendChild(el("span", "", s.enabled ? "Aktif (preferensi lokal)" : "Nonaktif (preferensi lokal)"));
    const sw = document.createElement("input");
    sw.type = "checkbox"; sw.checked = s.enabled;
    sw.setAttribute("aria-label", "Aktifkan skill " + s.name);
    sw.addEventListener("change", async () => {
      sw.disabled = true;
      await post("/api/skills/toggle", { id: s.id, enabled: sw.checked });
      loadSkills();
    });
    row.appendChild(sw); card.appendChild(row);
    frag.appendChild(card);
  }
  box.replaceChildren(frag);
}
$("btn-skill-close").addEventListener("click", () => {
  $("skill-detail").hidden = true;
});
$("skill-search").addEventListener("input", () => {
  clearTimeout(skillTimer); skillTimer = setTimeout(loadSkills, 180);
});

let workersState = { workers: [], tasks: [], wip: { active: 0, max: 3, queued: 0 } };
let activeWorkerId = null;
const WORKER_STATUS_LABEL = { siap: "siap", berjalan: "berjalan", menunggu: "menunggu",
  selesai: "selesai", terblokir: "terblokir", arsip: "arsip" };
function workerStatusClass(s) {
  return s === "berjalan" ? "warn" : (s === "selesai" || s === "siap") ? "ok" :
    s === "terblokir" ? "bad" : "";
}
async function loadWorkers() {
  const r = await api("/api/workers");
  consumeScheduleReports();
  if (!r.workers) return;
  workersState = r;
  $("wip-note").textContent = "WIP " + r.wip.active + "/" + r.wip.max +
    " aktif" + (r.wip.queued ? " · " + r.wip.queued + " antre" : "") +
    " · inferensi lokal " + ((r.inference || {}).active || 0) + "/1" +
    ". Task engine backend lokal = sumber status. Worker = sub-chat lokal deterministik, bukan agent eksternal.";
  const list = $("worker-list");
  const frag = document.createDocumentFragment();
  if (!r.workers.length)
    frag.appendChild(el("li", "history-empty", "Belum ada worker. Buat dengan tombol + Worker."));
  for (const w of r.workers) {
    const li = el("li", "worker-item" + (w.id === activeWorkerId ? " active" : "") +
      (w.archived ? " archived" : ""));
    const top = el("div", "worker-top");
    const pick = el("button", "worker-pick", w.name); pick.type = "button";
    pick.title = w.charter;
    pick.addEventListener("click", () => openWorker(w.id));
    top.append(pick, el("span", "badge " + workerStatusClass(w.status),
                        WORKER_STATUS_LABEL[w.status] || w.status));
    li.appendChild(top);
    li.appendChild(el("p", "worker-meta", w.role + " · " + w.charter));
    if (w.active_task)
      li.appendChild(el("p", "worker-meta",
        "Tugas aktif " + w.active_task.id + " (" + (w.active_task.state || w.active_task.status) + "): " + w.active_task.task));
    if (w.status_reason)
      li.appendChild(el("p", "worker-meta", "Alasan status: " + w.status_reason));
    if (w.waiting_for)
      li.appendChild(el("p", "worker-meta", "Menunggu: " + w.waiting_for));
    if (w.last_evidence)
      li.appendChild(el("p", "worker-meta", "Bukti terakhir: tier " +
        w.last_evidence.tier + ", verdict " + w.last_evidence.verdict +
        ", versi " + w.last_evidence.app_version));
    if (w.next_action)
      li.appendChild(el("p", "worker-meta", "Tindakan berikut: " + w.next_action));
    const actions = el("div", "worker-actions");
    const arch = el("button", "", w.archived ? "Pulihkan" : "Arsipkan");
    arch.type = "button";
    arch.addEventListener("click", async () => {
      const res = await post("/api/workers/archive", { id: w.id, archived: !w.archived });
      if (!res.ok) alert(res.error || "gagal mengarsipkan");
      loadWorkers(); if (activeWorkerId === w.id) openWorker(w.id);
    });
    const del = el("button", "", "Hapus"); del.type = "button";
    del.addEventListener("click", async () => {
      if (!confirm("Hapus worker " + w.name + "? Riwayat sub-chatnya ikut terhapus.")) return;
      const res = await post("/api/workers/delete", { id: w.id });
      if (!res.ok) alert(res.error || "gagal menghapus");
      if (activeWorkerId === w.id) showOrchestrator();
      loadWorkers();
    });
    const ren = el("button", "", "Ganti nama"); ren.type = "button";
    ren.setAttribute("aria-label", "Ganti nama worker " + w.name);
    ren.addEventListener("click", async () => {
      const name = prompt("Nama baru worker:", w.name);
      if (!name || !name.trim() || name.trim() === w.name) return;
      const res = await post("/api/workers/rename",
        { id: w.id, name: name.trim() });
      if (!res.ok) alert(res.error || "gagal mengganti nama");
      loadWorkers(); if (activeWorkerId === w.id) openWorker(w.id);
    });
    actions.append(ren, arch, del); li.appendChild(actions);
    frag.appendChild(li);
  }
  list.replaceChildren(frag);
  const sel = $("assign-worker");
  const prev = sel.value;
  sel.replaceChildren();
  for (const w of r.workers.filter(x => !x.archived)) {
    const opt = el("option", "", w.name + " (" + w.role + ")");
    opt.value = w.id; sel.appendChild(opt);
  }
  const pr = await api("/api/projects").catch(() => ({ projects: [] }));
  for (const p of pr.projects || []) {
    const ag = await api("/api/projects/agents?project_id=" + encodeURIComponent(p.id));
    for (const a of ag.agents || []) {
      const opt = el("option", "", "Agent proyek: " + a.name + " (" + p.name + ")" + (a.enabled ? "" : " — nonaktif"));
      opt.value = "agent:" + p.id + ":" + a.id; sel.appendChild(opt);
    }
  }
  if (prev) sel.value = prev;
  syncAssign();
}
function showOrchestrator() {
  activeWorkerId = null;
  $("worker-view").hidden = true;
  $("chat-messages").hidden = false;
  $("chat-composer").hidden = false;
  $("toolbar-note").textContent =
    "Orchestrator · routing + policy nyata · bukan model bahasa";
  loadWorkers();
}
async function openWorker(id) {
  activeWorkerId = id;
  const r = await api("/api/workers/detail?id=" + encodeURIComponent(id));
  const view = $("worker-view");
  if (!r.worker) { view.replaceChildren(el("p", "empty-note", "Worker tidak ditemukan.")); }
  else {
    const w = r.worker;
    $("toolbar-note").textContent = "Worker: " + w.name + " (" + w.role + ") · " +
      (WORKER_STATUS_LABEL[w.status] || w.status) + " · sub-chat lokal deterministik";
    const frag = document.createDocumentFragment();
    const head = el("div", "wv-head");
    head.appendChild(el("h3", "", w.name + " — " + w.role));
    head.appendChild(el("p", "", "Charter: " + w.charter));
    head.appendChild(el("p", "", "Status: " + w.status +
      (w.active_task ? " · tugas aktif: " + w.active_task.task : " · tidak ada tugas aktif")));
    const back = el("button", "plain", "Kembali ke Orchestrator"); back.type = "button";
    back.addEventListener("click", showOrchestrator);
    head.appendChild(back); frag.appendChild(head);
    const msgs = (r.messages || []).slice(-30);
    if (!msgs.length)
      frag.appendChild(el("p", "empty-note",
        "Belum ada percakapan worker ini. Tugaskan dari panel di atas atau chat orchestrator."));
    for (const m of msgs) {
      const d = el("div", "msg " + (m.role === "orchestrator" ? "user" : "assistant"));
      d.appendChild(el("p", "who", m.role === "orchestrator" ? "Orchestrator" :
        m.role === "qc" ? "QC" : w.name + " (lokal, deterministik)"));
      d.appendChild(el("p", "body", m.text));
      frag.appendChild(d);
    }
    for (const t of (r.tasks || []).slice(-10).reverse()) {
      if (!t.handoff && t.status !== "antre" && t.status !== "berjalan") continue;
      const box = el("div", "handoff");
      box.appendChild(el("p", "", "Tugas " + t.id + " · " + t.status + " · " + t.task));
      if (t.handoff) {
        const ev = t.handoff.evidence || {};
        box.appendChild(el("p", "", "Handoff pemilik " + t.handoff.owner +
          " · versi " + t.handoff.version + " · bukti tier " + ev.tier +
          ", verdict " + ev.verdict + ", rule " + ev.rule_id +
          ", policy " + (ev.policy_decision || "—") + " · " + ev.source));
      }
      if (t.qc)
        box.appendChild(el("p", "", "QC " + t.qc.reviewer + ": " +
          t.qc.verdict.toUpperCase() + " — " + t.qc.reason));
      if (t.waiting_for)
        box.appendChild(el("p", "note", "Menunggu: " + t.waiting_for));
      if (t.status === "berjalan" || (t.status === "antre" &&
          /^(retry diproses|inferensi lokal bebas)/.test(t.waiting_for || ""))) {
        const row = el("div", "row");
        const btn = el("button", "primary small", "Proses tugas");
        btn.type = "button";
        btn.addEventListener("click", async () => {
          btn.disabled = true;
          const res = await post("/api/workers/process",
            { task_id: t.id, reasoning_level: reasoningLevel(),
              jalur: reasoningLevel() === "lokal" ? "lokal" : "finishing" });
          if (!res.ok && !res.inference_queued)
            alert(res.error || res.message || "Pemrosesan gagal");
          await loadWorkers(); openWorker(id);
        });
        row.appendChild(btn);
        box.appendChild(row);
      }
      if (t.status === "menunggu_qc") {
        const row = el("div", "row");
        const sel = document.createElement("select");
        sel.setAttribute("aria-label", "Worker QC penilai");
        for (const qw of workersState.workers.filter(
            x => !x.archived && x.role.toLowerCase().includes("qc") && x.id !== t.worker_id)) {
          const opt = el("option", "", "QC: " + qw.name); opt.value = qw.id;
          sel.appendChild(opt);
        }
        const btn = el("button", "primary small", "Minta QC"); btn.type = "button";
        btn.disabled = !sel.options.length;
        btn.title = sel.options.length ? "" :
          "Tidak ada worker QC terpisah; buat worker berperan qc dulu";
        btn.addEventListener("click", async () => {
          btn.disabled = true;
          const res = await post("/api/handoffs/qc",
            { task_id: t.id, qc_worker_id: sel.value });
          if (!res.ok) alert(res.error || "QC gagal");
          await loadWorkers(); openWorker(id);
        });
        row.append(sel, btn);
        if (!sel.options.length)
          row.appendChild(el("span", "note",
            "Nonaktif: tidak ada worker QC terpisah; buat worker berperan qc dulu."));
        box.appendChild(row);
      }
      frag.appendChild(box);
    }
    view.replaceChildren(frag);
  }
  $("chat-messages").hidden = true;
  $("chat-composer").hidden = true;
  view.hidden = false;
  closeSidebarMobile();
  loadWorkers();
}
async function assignAndProcess(workerId, task) {
  const c = currentChat();
  const r = await post("/api/orchestrator/assign", { worker_id: workerId, task });
  if (!r.ok) {
    const fail = "Penugasan gagal: " + (r.error || "?");
    c.messages.push({ role: "assistant", text: fail });
    if (!activeWorkerId) appendMessage("assistant", fail, null);
    saveChats(); return r;
  }
  let note = r.message + " Tugas " + r.task.id + " untuk " + r.task.worker_name + ".";
  if (!r.queued) {
    const p = await post("/api/workers/process",
      { task_id: r.task.id, reasoning_level: reasoningLevel(), jalur: reasoningLevel() === "lokal" ? "lokal" : "finishing" });
    if (p.ok) {
      const ev = (p.task.handoff || {}).evidence || {};
      note += " " + p.message + " Bukti: tier " + ev.tier + ", verdict " +
        ev.verdict + ", rule " + ev.rule_id + ", versi " + ev.app_version + ".";
    } else note += " Pemrosesan gagal: " + (p.error || "?");
  }
  c.messages.push({ role: "assistant", text: note });
  if (!activeWorkerId) appendMessage("assistant", note, null);
  saveChats(); await loadWorkers();
  return r;
}
async function assignByName(name, task) {
  await loadWorkers();
  const w = workersState.workers.find(x => !x.archived &&
    x.name.toLowerCase() === name.toLowerCase());
  const c = currentChat();
  c.messages.push({ role: "user", text: "tugaskan " + name + ": " + task });
  if (c.title === "Percakapan baru") c.title = ("Tugas " + name).slice(0, 48);
  saveChats(); renderHistory(); appendMessage("user", "tugaskan " + name + ": " + task, null);
  if (!w) {
    const fail = "Worker \"" + name + "\" tidak ditemukan/terarsip. Worker aktif: " +
      workersState.workers.filter(x => !x.archived).map(x => x.name).join(", ") + ".";
    c.messages.push({ role: "assistant", text: fail });
    appendMessage("assistant", fail, null); saveChats(); return;
  }
  await assignAndProcess(w.id, task);
}
function syncAssign() {
  const ready = !!$("assign-task").value.trim() && !!$("assign-worker").value;
  $("btn-assign").disabled = !ready;
  $("assign-reason").textContent = ready ? "" :
    !$("assign-worker").value
      ? "Pilih worker/agent tujuan dulu untuk mengaktifkan Tugaskan."
      : "Isi tugas dulu untuk mengaktifkan Tugaskan.";
}
$("btn-assign").addEventListener("click", (e) => busy(e.currentTarget, async () => {
  const task = $("assign-task").value.trim();
  const target = $("assign-worker").value;
  if (!task || !target) return;
  const label = $("assign-worker").selectedOptions[0].textContent;
  $("assign-task").value = ""; syncAssign();
  const c = currentChat();
  c.messages.push({ role: "user", text: "tugaskan " + label + ": " + task });
  saveChats(); renderHistory();
  if (!activeWorkerId)
    appendMessage("user", "tugaskan " + label + ": " + task, null);
  if (target.startsWith("agent:")) {
    const [, projectId, agentId] = target.split(":");
    const r = await post("/api/projects/agents/assign",
      { project_id: projectId, agent_id: agentId, task });
    const note = r.ok === false
      ? "Penugasan agent ditolak (" + (r.status || "gagal") + "): " +
        (r.detail || r.error || "?")
      : "Hasil agent " + label + " tercatat, menunggu QC terpisah.";
    c.messages.push({ role: "assistant", text: note });
    if (!activeWorkerId) appendMessage("assistant", note, null);
    saveChats();
  } else {
    await assignAndProcess(target, task);
  }
  if (activeWorkerId) openWorker(activeWorkerId);
}));
$("assign-task").addEventListener("input", syncAssign);
$("assign-worker").addEventListener("change", syncAssign);
$("assign-task").addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); $("btn-assign").click(); }
});
$("btn-new-worker").addEventListener("click", () => {
  const form = $("worker-form");
  form.hidden = !form.hidden;
  if (!form.hidden) $("worker-name").focus();
});
$("worker-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const r = await post("/api/workers", { name: $("worker-name").value,
    role: $("worker-role").value, charter: $("worker-charter").value });
  if (!r.ok) { $("worker-form-note").textContent = r.error || "gagal membuat worker"; return; }
  $("worker-name").value = $("worker-role").value = $("worker-charter").value = "";
  $("worker-form-note").textContent = "Worker " + r.worker.name + " dibuat (status siap).";
  $("worker-form").hidden = true;
  await loadWorkers(); openWorker(r.worker.id);
});
loadWorkers();

let attachedName = null;
let attachedAnalysis = null;
let attachedUrl = null;
let attachKind = "file";
const ATTACH_MAX = { camera: 10 * 1024 * 1024, photo: 10 * 1024 * 1024,
                     file: 5 * 1024 * 1024 };
const ATTACH_FILE_TYPES = ["text/plain", "text/markdown", "application/pdf",
  "application/json", "text/csv", "image/png", "image/jpeg", "image/webp"];
function clearAttachment() {
  attachedName = null;
  attachedAnalysis = null;
  if (attachedUrl) URL.revokeObjectURL(attachedUrl);
  attachedUrl = null;
  $("attach-chip").hidden = true;
  $("attach-preview").hidden = true;
  $("attach-preview").removeAttribute("src");
  $("attach-input").value = "";
}
function goTab(name) {
  showTab(name);
  window.scrollTo({ top: 0, behavior: "smooth" });
}
for (const b of document.querySelectorAll(".bottom-nav [data-nav]")) {
  b.addEventListener("click", () => {
    if (b.dataset.nav === "worker") {
      goTab("chat");
      b.setAttribute("aria-current", "page");
      if (window.innerWidth <= 900) $("btn-sidebar").click();
      else $("worker-list").scrollIntoView({ behavior: "smooth" });
    } else goTab(b.dataset.nav);
  });
}
for (const card of document.querySelectorAll(".menu-card[data-go]")) {
  card.addEventListener("click", () => {
    if (card.dataset.go === "worker") {
      goTab("chat");
      if (window.innerWidth <= 900) $("btn-sidebar").click();
    } else goTab(card.dataset.go);
  });
}
const REASONING_LABELS = { lokal: "Lokal saja", standar: "Reasoning standar",
  lebih_besar: "Reasoning lebih besar" };
function reasoningLevel() {
  const v = localStorage.getItem("rusaai-reasoning-level");
  return REASONING_LABELS[v] ? v : "lokal";
}
function setReasoningLevel(level) {
  if (!REASONING_LABELS[level]) level = "lokal";
  localStorage.setItem("rusaai-reasoning-level", level);
  syncReasoningBox();
}
let bigManualProviders = [], bigLastTaskId = null;
const bigProjectId = () => $("big-project-select")?.value || null;
function citationValidationText(v) {
  return v ? v.label + " (" + v.verified_count + "/" + v.total +
    (v.reason ? ", " + v.reason : "") + ") — " + v.detail
    : "sitasi tidak terverifikasi";
}
function bigProvider() {
  const v = localStorage.getItem("rusaai-big-provider");
  return ["chatgpt", "claude", "gemini"].includes(v) ? v : "chatgpt";
}
function bigProviderInfo(id) {
  return bigManualProviders.find((x) => x.id === id) || null;
}
function syncReasoningBox() {
  const level = reasoningLevel();
  const big = $("pill-big").querySelector(".st-text").textContent;
  const blocked = big.includes("BLOCKED");
  const model = big.match(/\(([^)]+)\)/);
  const sel = bigProviderInfo(bigProvider());
  const manualSuffix = sel && sel.status === "impor_manual_terbukti"
    ? " · " + sel.label + " impor manual terbukti"
    : sel && sel.status === "menunggu_jawaban"
    ? " · menunggu jawaban " + sel.label : "";
  $("reasoning-active").textContent = REASONING_LABELS[level] +
    (level !== "lokal" && manualSuffix ? manualSuffix :
     level !== "lokal" && blocked ? " · BLOCKED" :
     level !== "lokal" && model ? " · " + model[1] : "");
  for (const b of document.querySelectorAll("[data-reasoning-level]"))
    b.setAttribute("aria-checked", String(b.dataset.reasoningLevel === level));
  for (const n of document.querySelectorAll("[data-level-note]")) {
    const big2 = n.closest("[data-reasoning-level]").dataset.reasoningLevel === "lebih_besar";
    n.textContent = "paket teredaksi ke finishing model besar, tanpa akses tool · " +
      (sel ? sel.label + " manual: " + sel.status_label + " · " :
       blocked ? "jalur env BLOCKED_NEEDS_BIG_MODEL · " :
       (model ? model[1] + " · " : "")) +
      "maks " + (big2 ? "4.096" : "1.024") + " token";
  }
  $("reasoning-note").textContent =
    "Lokal saja: data tetap lokal. Reasoning: paket teredaksi ke finishing model besar, tanpa akses tool. " +
    (blocked ? "Jalur env/API: BLOCKED_NEEDS_BIG_MODEL. " :
     "Model besar env terkonfigurasi" + (model ? " (" + model[1] + ")" : "") + ". ") +
    "Tanpa API: salin paket di bawah, login + kirim manual di situs resmi penyedia, lalu impor jawabannya" +
    (sel ? " — " + sel.label + ": " + sel.status_label + "." : ".");
  $("plus-think-note").textContent = sel
    ? sel.label + " manual: " + sel.status_label
    : blocked ? "BLOCKED_NEEDS_BIG_MODEL — jalur manual di kotak Model reasoning"
    : "reasoning lebih besar · maks 4.096 token";
}
function syncBigManualButtons() {
  const sel = bigProviderInfo(bigProvider());
  for (const b of document.querySelectorAll("[data-big-provider]")) {
    b.setAttribute("aria-pressed", String(b.dataset.bigProvider === bigProvider()));
    const info = bigProviderInfo(b.dataset.bigProvider), span = b.querySelector("[data-big-status]");
    if (span) span.textContent = info ? info.status_label +
      (info.last_import?.citation ? " · " + info.last_import.citation : "") : "memuat status…";
  }
  const hasTask = !!$("chat-text").value.trim();
  $("btn-big-copy").disabled = !hasTask;
  $("btn-big-copy").title = hasTask ? "Buat paket teredaksi dari pesan kolom chat lalu salin"
    : "Isi pesan di kolom chat dulu; pesan itu jadi tugas paket teredaksi";
  $("btn-big-open").disabled = !sel;
  $("btn-big-open").title = sel ? "Buka situs resmi " + sel.label + " di tab baru; login + kirim manual"
    : "Menunggu status penyedia dari server lokal";
  const ready = !!($("big-import-model").value.trim() && $("big-import-answer").value.trim());
  $("btn-big-import").disabled = !ready;
  $("btn-big-import").title = ready ? "Simpan impor + validasi sitasi [src-…, halaman N]"
    : "Isi nama model dan jawaban dulu";
}
async function loadBigManual() {
  try {
    const r = await api("/api/big-model/manual");
    if (!r.ok || !Array.isArray(r.providers)) throw new Error(r.error || "status tidak tersedia");
    bigManualProviders = r.providers;
    const sel = bigProviderInfo(bigProvider());
    const pc = sel?.pending_context;
    if (pc?.task_id) bigLastTaskId = pc.task_id;
    $("big-manual-note").textContent = sel ? sel.label + ": " + sel.status_label +
      (pc ? " · paket " + pc.task_id + (pc.project_id
        ? " proyek " + pc.project_id + " v" + pc.context_version
        : " tanpa konteks proyek") : "") +
      (sel.last_import?.citation ? " · impor terakhir: " + sel.last_import.citation +
        " · " + citationValidationText(sel.last_import.citation_validation) : "") +
      ". Tanpa API: RusaAi tidak login/mengirim untuk Anda." : "Status penyedia tidak tersedia.";
  } catch (e) { $("big-manual-note").textContent = "Status penyedia gagal dimuat: " + e.message; }
  try {
    const pr = await api("/api/projects"), s = $("big-project-select"), k = s.value;
    s.replaceChildren(s.options[0]); // opsi tanpa konteks dari HTML
    for (const p of pr.projects || [])
      s.append(new Option(p.name + " (" + p.id + ", v" + p.context_version + ", " + p.source_count + " sumber)", p.id));
    s.value = [...s.options].some((o) => o.value === k) ? k : "";
  } catch (e) {}
  syncBigManualButtons(); syncReasoningBox();
}
for (const b of document.querySelectorAll("[data-big-provider]"))
  b.addEventListener("click", () => {
    localStorage.setItem("rusaai-big-provider", b.dataset.bigProvider);
    syncBigManualButtons(); syncReasoningBox(); loadBigManual();
  });
$("btn-big-copy").addEventListener("click", async () => {
  const task = $("chat-text").value.trim();
  if (!task) return syncBigManualButtons();
  $("btn-big-copy").disabled = true;
  try {
    const r = await post("/api/big-model/manual/packet",
      { provider: bigProvider(), task, reasoning_level: reasoningLevel(),
        project_id: bigProjectId() });
    if (!r.ok) throw new Error(r.error || "paket gagal dibuat");
    bigLastTaskId = r.task_id;
    const box = $("big-packet-text"); box.value = r.packet_text; box.hidden = false;
    let copied = false;
    try { await navigator.clipboard.writeText(r.packet_text); copied = true; }
    catch (e) { box.focus(); box.select(); }
    $("big-manual-note").textContent = "Paket " + r.task_id + " dibuat (" +
      (r.project_id ? r.konteks_paket.sources.length + " sumber ID+halaman"
        : "tanpa konteks proyek") + "); status: " +
      r.provider.status_label + ". " + (copied
        ? "Sudah tersalin — buka penyedia, login manual, tempel, kirim sendiri."
        : "Clipboard gagal; salin manual dari kotak teks paket.");
    await loadBigManual();
  } catch (e) { $("big-manual-note").textContent = "Paket gagal: " + e.message; }
  syncBigManualButtons();
});
$("btn-big-open").addEventListener("click", () => {
  const sel = bigProviderInfo(bigProvider());
  if (!sel) return syncBigManualButtons();
  window.open(sel.url, "_blank", "noopener,noreferrer");
  $("big-manual-note").textContent = "Tab " + sel.label +
    " dibuka di situs resminya. Login + kirim paket manual di sana; RusaAi tidak mengakses akun Anda.";
});
$("btn-big-import-toggle").addEventListener("click", () => {
  const form = $("big-import-form"); form.hidden = !form.hidden;
  $("btn-big-import-toggle").setAttribute("aria-expanded", String(!form.hidden));
  if (!form.hidden) $("big-import-model").focus();
  syncBigManualButtons();
});
$("big-import-model").addEventListener("input", syncBigManualButtons);
$("big-import-answer").addEventListener("input", syncBigManualButtons);
$("chat-text").addEventListener("input", syncBigManualButtons);
$("btn-big-import").addEventListener("click", async () => {
  $("btn-big-import").disabled = true;
  try {
    const r = await post("/api/big-model/manual/import",
      { provider: bigProvider(), model: $("big-import-model").value.trim(),
        answer: $("big-import-answer").value,
        project_id: bigProjectId(), task_id: bigLastTaskId });
    if (!r.ok) throw new Error(r.error || "impor gagal");
    const val = citationValidationText(r.citation_validation);
    const text = "Jawaban impor model besar — sitasi: " + r.citation +
      "\nValidasi sitasi sumber: " + val + "\n\n" + r.import.answer +
      (r.import.reasoning_summary ? "\n\nRingkasan reasoning: " + r.import.reasoning_summary : "");
    currentChat().messages.push({ role: "assistant", text });
    appendMessage("assistant", text, null); saveChats(); renderHistory();
    $("big-import-answer").value = "";
    $("big-manual-note").textContent = "Impor tersimpan. Validasi sitasi sumber: " +
      val + ". Status: " + r.provider.status_label + ".";
    await loadBigManual();
  } catch (e) { $("big-manual-note").textContent = "Impor gagal: " + e.message; }
  syncBigManualButtons();
});
loadBigManual();
$("btn-reasoning").addEventListener("click", () => {
  const menu = $("reasoning-menu");
  menu.hidden = !menu.hidden;
  $("btn-reasoning").setAttribute("aria-expanded", String(!menu.hidden));
  syncReasoningBox(); syncBigManualButtons();
  if (!menu.hidden) loadBigManual();
});
for (const b of document.querySelectorAll("[data-reasoning-level]"))
  b.addEventListener("click", () => {
    setReasoningLevel(b.dataset.reasoningLevel);
    $("reasoning-menu").hidden = true;
    $("btn-reasoning").setAttribute("aria-expanded", "false");
    $("chat-text").focus();
  });
document.addEventListener("click", (e) => {
  if (!$("reasoning-menu").hidden && !e.target.closest(".reasoning-box-wrap")) {
    $("reasoning-menu").hidden = true;
    $("btn-reasoning").setAttribute("aria-expanded", "false");
  }
});
syncReasoningBox();
setTimeout(syncReasoningBox, 1200);
$("btn-plus").addEventListener("click", () => {
  const menu = $("plus-menu");
  menu.hidden = !menu.hidden;
  $("btn-plus").setAttribute("aria-expanded", String(!menu.hidden));
  syncReasoningBox();
});
document.addEventListener("click", (e) => {
  if (!$("plus-menu").hidden && !e.target.closest(".composer")) {
    $("plus-menu").hidden = true;
    $("btn-plus").setAttribute("aria-expanded", "false");
  }
});
for (const item of document.querySelectorAll("[data-plus]")) {
  item.addEventListener("click", () => {
    $("plus-menu").hidden = true;
    const input = $("attach-input");
    attachKind = item.dataset.plus;
    if (item.dataset.plus === "camera") {
      input.accept = "image/*"; input.setAttribute("capture", "environment");
      input.click();
    } else if (item.dataset.plus === "photo") {
      input.accept = "image/*"; input.removeAttribute("capture"); input.click();
    } else if (item.dataset.plus === "file") {
      input.accept = ""; input.removeAttribute("capture"); input.click();
    } else if (item.dataset.plus === "plugin") goTab("plugin");
    else if (item.dataset.plus === "think") {
      setReasoningLevel("lebih_besar");
      $("chat-text").focus();
    }
  });
}
$("attach-input").addEventListener("change", async () => {
  const file = $("attach-input").files[0];
  const err = $("attach-error");
  err.hidden = true;
  if (!file) return;
  const fail = (msg) => { err.textContent = msg; err.hidden = false;
    $("attach-input").value = ""; };
  if ((attachKind === "camera" || attachKind === "photo") &&
      !file.type.startsWith("image/"))
    return fail("Lampiran ditolak: Kamera/Foto hanya menerima gambar, berkas ini " +
      (file.type || "tanpa jenis") + ".");
  if (attachKind === "file" && file.type &&
      !ATTACH_FILE_TYPES.includes(file.type))
    return fail("Lampiran ditolak: jenis " + file.type +
      " tidak diizinkan. Jenis file yang diterima: teks, markdown, PDF, JSON, CSV, PNG/JPEG/WebP.");
  const max = ATTACH_MAX[attachKind] || ATTACH_MAX.file;
  if (file.size > max)
    return fail("Lampiran ditolak: ukuran " +
      (file.size / 1048576).toFixed(1) + " MB melebihi batas " +
      (max / 1048576) + " MB untuk " + attachKind + ".");
  clearAttachment();
  attachedName = file.name;
  const sizeKb = Math.max(1, Math.round(file.size / 1024));
  $("attach-name").textContent = "Lampiran lokal: " + file.name + " (" +
    sizeKb + " KB) — menganalisis isi…";
  $("attach-chip").hidden = false;
  if (file.type.startsWith("image/")) {
    attachedUrl = URL.createObjectURL(file);
    $("attach-preview").src = attachedUrl;
    $("attach-preview").hidden = false;
  }
  try {
    const buf = new Uint8Array(await file.arrayBuffer());
    let bin = "";
    for (let i = 0; i < buf.length; i += 32768)
      bin += String.fromCharCode.apply(null, buf.subarray(i, i + 32768));
    const r = await post("/api/attachments/analyze",
      { filename: file.name, content_b64: btoa(bin) });
    if (attachedName !== file.name) return;
    attachedAnalysis = r;
    const a = r.analysis || {};
    $("attach-name").textContent = "Lampiran " + r.status_label + ": " +
      file.name + " (" + sizeKb + " KB" +
      (a.kind ? ", " + a.kind : "") +
      (a.char_count ? ", " + a.char_count + " karakter" : "") + ") — " +
      (r.note || "") + ((a.warnings || []).length
        ? " " + a.warnings.join(" ") : "") +
      (a.error ? " " + a.error : "");
  } catch (e) {
    if (attachedName !== file.name) return;
    attachedAnalysis = null;
    $("attach-name").textContent = "Lampiran lokal: " + file.name +
      " — analisis gagal (" + e.message +
      "); isinya TIDAK dianalisis model.";
  }
});
$("btn-attach-remove").addEventListener("click", clearAttachment);

let editingScheduleId = null;
function jakartaEpoch(value) {
  const m = value.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
  if (!m) return null;
  return Math.floor(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4] - 7, +m[5]) / 1000);
}
function jakartaInput(epoch) {
  const d = new Date((epoch + 7 * 3600) * 1000);
  return d.toISOString().slice(0, 16);
}
async function loadSchedules() {
  const box = $("schedule-list");
  box.replaceChildren(el("p", "hint", "Memuat jadwal…"));
  const [r, w, pr] = await Promise.all([api("/api/schedules"), api("/api/workers"), api("/api/projects")]);
  const sel = $("schedule-worker");
  const prev = sel.value;
  sel.replaceChildren();
  const orch = el("option", "", "Orchestrator"); orch.value = "orchestrator";
  sel.appendChild(orch);
  for (const worker of (w.workers || []).filter(x => !x.archived)) {
    const opt = el("option", "", "Worker: " + worker.name);
    opt.value = worker.id; sel.appendChild(opt);
  }
  for (const p of pr.projects || []) {
    const ag = await api("/api/projects/agents?project_id=" + encodeURIComponent(p.id));
    for (const a of ag.agents || []) {
      const opt = el("option", "", "Agent proyek: " + a.name + " (" + p.name + ")" + (a.enabled ? "" : " — nonaktif"));
      opt.value = "agent:" + p.id + ":" + a.id; sel.appendChild(opt);
    }
  }
  if (prev) sel.value = prev;
  box.replaceChildren();
  if (!r.schedules) {
    box.appendChild(el("p", "empty-note", "Gagal memuat jadwal: " + (r.error || "?")));
    return;
  }
  if (!r.schedules.length)
    box.appendChild(el("p", "empty-note",
      "Belum ada jadwal. Buat jadwal pertama dengan formulir di atas."));
  const frag = document.createDocumentFragment();
  for (const sc of r.schedules) {
    const card = el("article", "card");
    const head = el("header");
    head.appendChild(el("h3", "", sc.name));
    head.appendChild(el("span", "badge " + (sc.enabled ? "ok" : "warn"),
      sc.enabled ? "AKTIF" : "JEDA/NONAKTIF"));
    card.appendChild(head);
    card.appendChild(el("p", "role", sc.task));
    card.appendChild(el("p", "note", "Pola " + sc.pattern + " · tujuan " +
      (sc.target_label || (sc.worker_id === "orchestrator" ? "Orchestrator" : sc.worker_id)) +
      " · reasoning " + sc.reasoning_level));
    card.appendChild(el("p", "note", "Berikutnya: " +
      (sc.next_run_jakarta || "—") + " (Asia/Jakarta)"));
    card.appendChild(el("p", "note", "Hasil terakhir: " +
      (sc.last_result ? sc.last_result.status + " — " + sc.last_result.reason
                      : "belum pernah jalan")));
    const row = el("div", "row");
    const runBtn = el("button", "primary small", "Jalankan sekarang");
    runBtn.type = "button";
    runBtn.addEventListener("click", async () => {
      runBtn.disabled = true;
      const res = await post("/api/schedules/run-now", { id: sc.id });
      $("schedule-form-note").textContent = res.run
        ? "Jalankan sekarang: " + res.run.status + " — " + res.run.reason
        : "Gagal: " + (res.error || "?");
      loadSchedules();
    });
    const pauseBtn = el("button", "", sc.enabled ? "Jeda" : "Lanjutkan");
    pauseBtn.type = "button";
    pauseBtn.addEventListener("click", async () => {
      await post("/api/schedules/update", { id: sc.id, enabled: !sc.enabled });
      loadSchedules();
    });
    const editBtn = el("button", "", "Ubah"); editBtn.type = "button";
    editBtn.addEventListener("click", () => {
      editingScheduleId = sc.id;
      $("schedule-name").value = sc.name;
      $("schedule-task").value = sc.task;
      $("schedule-worker").value = sc.target_type === "agent_proyek" ? "agent:" + sc.project_id + ":" + sc.agent_id : sc.worker_id;
      $("schedule-start").value = jakartaInput(sc.start_at);
      $("schedule-pattern").value = sc.pattern;
      $("schedule-reasoning").value = sc.reasoning_level;
      $("schedule-enabled").checked = sc.enabled;
      $("btn-schedule-save").textContent = "Simpan perubahan jadwal";
      $("btn-schedule-cancel-edit").hidden = false;
      $("schedule-name").focus();
    });
    const delBtn = el("button", "", "Hapus"); delBtn.type = "button";
    delBtn.addEventListener("click", async () => {
      if (!confirm("Hapus jadwal " + sc.name + "?")) return;
      await post("/api/schedules/delete", { id: sc.id });
      loadSchedules();
    });
    row.append(runBtn, pauseBtn, editBtn, delBtn);
    card.appendChild(row);
    frag.appendChild(card);
  }
  box.replaceChildren(frag);
  const runs = $("schedule-runs");
  runs.replaceChildren();
  if (!(r.runs || []).length)
    runs.appendChild(el("p", "empty-note", "Belum ada riwayat eksekusi jadwal."));
  for (const run of (r.runs || []).slice().reverse()) {
    const d = el("div", "handoff");
    d.appendChild(el("p", "", run.schedule_name + " · slot " +
      run.slot_jakarta + " · " + run.status + " — " + run.reason));
    if (run.evidence)
      d.appendChild(el("p", "", "Bukti: tier " + (run.evidence.tier || "—") +
        ", verdict " + (run.evidence.verdict || "—") + ", rule " +
        (run.evidence.rule_id || "—") +
        (run.task_id ? ", tugas " + run.task_id : "")));
    runs.appendChild(d);
  }
}
$("schedule-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const start = jakartaEpoch($("schedule-start").value);
  if (!start) {
    $("schedule-form-note").textContent =
      "Tanggal+jam mulai wajib diisi (Asia/Jakarta).";
    return;
  }
  const target = $("schedule-worker").value;
  const agentParts = target.startsWith("agent:") ? target.split(":") : null;
  const body = { name: $("schedule-name").value,
    task: $("schedule-task").value,
    worker_id: agentParts ? "orchestrator" : target,
    target_type: agentParts ? "agent_proyek" : (target === "orchestrator" ? "orchestrator" : "worker"),
    project_id: agentParts ? agentParts[1] : null,
    agent_id: agentParts ? agentParts[2] : null,
    start_at: start, pattern: $("schedule-pattern").value,
    reasoning_level: $("schedule-reasoning").value,
    enabled: $("schedule-enabled").checked };
  const r = editingScheduleId
    ? await post("/api/schedules/update", { id: editingScheduleId, ...body })
    : await post("/api/schedules", body);
  if (!r.ok) {
    $("schedule-form-note").textContent = "Gagal: " + (r.error || "?");
    return;
  }
  editingScheduleId = null;
  $("btn-schedule-save").textContent = "Buat jadwal";
  $("btn-schedule-cancel-edit").hidden = true;
  $("schedule-form-note").textContent = "Jadwal tersimpan. Berikutnya: " +
    (r.schedule.next_run_jakarta || "—") + " (Asia/Jakarta).";
  loadSchedules();
});
$("btn-schedule-cancel-edit").addEventListener("click", () => {
  editingScheduleId = null;
  $("btn-schedule-save").textContent = "Buat jadwal";
  $("btn-schedule-cancel-edit").hidden = true;
  $("schedule-form-note").textContent = "Ubah jadwal dibatalkan.";
});

async function consumeScheduleReports() {
  try {
    const r = await api("/api/schedules");
    const seen = JSON.parse(localStorage.getItem("rusaai-schedule-reports-seen") || "[]");
    const fresh = (r.reports || []).filter(x => !seen.includes(x.id));
    if (!fresh.length) return;
    const c = currentChat();
    for (const report of fresh) {
      c.messages.push({ role: "assistant", text: report.text });
      if (!activeWorkerId) appendMessage("assistant", report.text, null);
      seen.push(report.id);
    }
    localStorage.setItem("rusaai-schedule-reports-seen",
      JSON.stringify(seen.slice(-100)));
    saveChats(); renderHistory();
  } catch (e) { /* laporan diambil lagi pada muat berikutnya */ }
}

async function loadFlow() {
  const detail = $("flow-detail"), cards = $("flow-cards"), load = $("flow-load");
  detail.textContent = "Memprobe VPS Mode Flow lewat gateway backend lokal…";
  try {
    const f = await api("/api/flow");
    try { localStorage.setItem("rusaai-flow-mode", f.mode); } catch (e) {}
    for (const b of document.querySelectorAll("[data-flow-mode]"))
      b.setAttribute("aria-checked", String(b.dataset.flowMode === f.mode));
    detail.textContent = f.mode_label + " · VPS: " + f.vps_status +
      (f.premium_active ? " · premium AKTIF" : " · premium belum aktif") +
      (f.degradation ? " · " + f.degradation : "") + ". " + f.detail;
    cards.replaceChildren();
    for (const key of ["verity_mcp", "zero_cost_studio_mcp"]) {
      const m = f.mcp[key], card = el("article", "card");
      const head = el("header"); head.appendChild(el("h3", "", m.label + " — VPS Mode Flow"));
      head.appendChild(el("span", "badge " + (m.ok ? "ok" : "warn"), m.status));
      card.appendChild(head);
      const checks = el("ul", "checks");
      checks.appendChild(checkItem(m.configured, "endpoint",
        m.configured ? m.endpoint : "belum terkonfigurasi (" + m.env_url + ")", !m.configured));
      checks.appendChild(checkItem(m.auth_configured, "autentikasi",
        m.auth_configured ? "token dari env gateway lokal (tidak ke browser)" : "token env belum diisi",
        !m.auth_configured));
      checks.appendChild(checkItem(m.ok, "health MCP",
        m.ok ? m.tool_count + " tool · " + m.latency_ms + " ms" : (m.detail || m.status), !m.ok));
      card.appendChild(checks); cards.appendChild(card);
    }
    const lok = f.worker_load.lokal;
    load.replaceChildren(
      checkItem(false, "beban worker VPS Mode Flow", f.worker_load.vps_note, true),
      checkItem(true, "worker lokal", lok.worker_aktif + " aktif · " + lok.tugas_antre + " antre — tetap jalan di PC ini"),
      checkItem(false, "jadwal di VPS Mode Flow", f.schedules_vps_note, true),
      checkItem(true, "jadwal lokal", lok.jadwal_aktif + "/" + lok.jadwal_total + " aktif (halaman Terjadwal)"),
      checkItem(true, "gateway", f.gateway),
      checkItem(true, "biaya", f.purchase_note));
    loadHealth();
  } catch (e) { detail.textContent = "Gagal memuat status Mode Flow: " + e.message; }
}
for (const b of document.querySelectorAll("[data-flow-mode]"))
  b.addEventListener("click", async () => {
    const f = await post("/api/flow/mode", { mode: b.dataset.flowMode });
    if (f.ok === false) { $("flow-detail").textContent = "Gagal pindah mode: " + (f.error || "?"); return; }
    loadFlow();
  });
$("btn-flow-refresh").addEventListener("click", (e) => busy(e.currentTarget, loadFlow));

let tplEditId = null, tplSearchTimer = null;
function useTemplate(t) {
  const f = t.fields || {};
  if (t.category === "jadwal") {
    $("schedule-name").value = t.name; $("schedule-task").value = t.body;
    if (f.pattern) $("schedule-pattern").value = f.pattern;
    if (f.reasoning_level) $("schedule-reasoning").value = f.reasoning_level;
    if (f.worker_id) $("schedule-worker").value = f.worker_id;
    goTab("schedule");
    $("schedule-form-note").textContent = "Template \u201c" + t.name +
      "\u201d mengisi form jadwal. Isi variabel {{...}}, lalu simpan sendiri sebagai jadwal.";
  } else if (t.category === "worker") {
    $("worker-name").value = t.name;
    $("worker-role").value = f.role || "";
    $("worker-charter").value = t.body;
    $("worker-form").hidden = false; goTab("chat");
    $("worker-form-note").textContent = "Template mengisi form worker; periksa variabel {{...}} lalu buat sendiri.";
  } else {
    $("chat-text").value = t.body; goTab("chat"); syncComposer();
    $("chat-text").focus();
  }
}
async function loadTemplates() {
  const q = encodeURIComponent($("template-search").value.trim());
  const cat = encodeURIComponent($("template-category").value);
  const data = await api("/api/templates?q=" + q + "&category=" + cat);
  const list = $("template-list"); list.replaceChildren();
  $("template-note").textContent = data.templates.length + " template · " + data.note;
  if (!data.templates.length)
    list.appendChild(el("p", "note", "Tidak ada template cocok. Ubah pencarian/kategori atau buat sendiri."));
  for (const t of data.templates) {
    const card = el("article", "card");
    const head = el("header"); head.appendChild(el("h3", "", t.name));
    head.appendChild(el("span", "badge warn", t.category + (t.builtin ? " · bawaan" : "")));
    card.appendChild(head);
    card.appendChild(el("p", "role", t.description || ""));
    if (t.variables.length)
      card.appendChild(el("p", "note", "Variabel: " + t.variables.map(v => "{{" + v + "}}").join(" ")));
    const row = el("div", "row");
    const use = el("button", "primary small", "Pakai");
    use.setAttribute("aria-label", "Pakai template " + t.name);
    use.addEventListener("click", () => useTemplate(t));
    const prev = el("button", "small", "Pratinjau");
    prev.addEventListener("click", () => {
      $("template-preview").hidden = false;
      $("template-preview-name").textContent = t.name + " (" + t.category + ")";
      $("template-preview-body").textContent = t.body;
      $("template-preview-vars").textContent = t.variables.length
        ? "Variabel untuk diisi: " + t.variables.map(v => "{{" + v + "}}").join(" ") : "Tanpa variabel.";
    });
    const dup = el("button", "small", "Duplikat");
    dup.addEventListener("click", async () => {
      await post("/api/templates/duplicate", { id: t.id }); loadTemplates(); });
    row.append(use, prev, dup);
    if (!t.builtin) {
      const edit = el("button", "small", "Ubah");
      edit.addEventListener("click", () => {
        tplEditId = t.id; $("template-form-title").textContent = "Ubah template";
        $("tpl-name").value = t.name; $("tpl-category").value = t.category;
        $("tpl-description").value = t.description || ""; $("tpl-body").value = t.body;
        $("btn-tpl-cancel-edit").hidden = false; $("tpl-name").focus(); });
      const del = el("button", "small", "Hapus");
      del.addEventListener("click", async () => {
        await post("/api/templates/delete", { id: t.id }); loadTemplates(); });
      row.append(edit, del);
    }
    card.appendChild(row); list.appendChild(card);
  }
  const [sched, work] = await Promise.all([api("/api/schedules"), api("/api/workers")]);
  const selS = $("tpl-from-schedule"); selS.replaceChildren();
  for (const sc of sched.schedules || []) {
    const o = el("option", "", sc.name); o.value = sc.id; selS.appendChild(o); }
  if (!selS.children.length) { const o = el("option", "", "(belum ada jadwal)"); o.value = ""; selS.appendChild(o); }
  const selW = $("tpl-from-worker"); selW.replaceChildren();
  for (const w of work.workers || []) {
    const o = el("option", "", w.name); o.value = w.id; selW.appendChild(o); }
}
$("template-search").addEventListener("input", () => {
  clearTimeout(tplSearchTimer); tplSearchTimer = setTimeout(loadTemplates, 180); });
$("template-category").addEventListener("change", loadTemplates);
$("btn-template-close").addEventListener("click", () => { $("template-preview").hidden = true; });
$("template-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = { name: $("tpl-name").value, category: $("tpl-category").value,
    description: $("tpl-description").value, body: $("tpl-body").value, fields: {} };
  const r = tplEditId ? await post("/api/templates/update", { id: tplEditId, ...body })
                      : await post("/api/templates", body);
  $("template-note").textContent = r.ok === false ? "Gagal: " + (r.error || "?")
    : "Template tersimpan lokal.";
  if (r.ok !== false) { tplEditId = null; e.target.reset();
    $("template-form-title").textContent = "Buat template sendiri";
    $("btn-tpl-cancel-edit").hidden = true; loadTemplates(); }
});
$("btn-tpl-cancel-edit").addEventListener("click", () => {
  tplEditId = null; $("template-form").reset();
  $("template-form-title").textContent = "Buat template sendiri";
  $("btn-tpl-cancel-edit").hidden = true; });
async function tplFrom(kind, selId) {
  const id = $(selId).value;
  if (!id) { $("template-note").textContent = "Belum ada sumber untuk disimpan."; return; }
  const r = await post("/api/templates/from-existing", { kind, source_id: id });
  $("template-note").textContent = r.ok === false ? "Gagal: " + (r.error || "?")
    : "Tersimpan sebagai template (tidak menjalankan apa pun).";
  loadTemplates();
}
$("btn-tpl-from-schedule").addEventListener("click", () => tplFrom("jadwal", "tpl-from-schedule"));
$("btn-tpl-from-worker").addEventListener("click", () => tplFrom("worker", "tpl-from-worker"));
$("btn-tpl-export").addEventListener("click", async () => {
  const data = await api("/api/templates/export");
  const blob = new Blob([JSON.stringify(data, null, 1)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "rusaai-templates.json"; a.click();
  URL.revokeObjectURL(a.href);
});
$("btn-tpl-import").addEventListener("click", () => $("tpl-import-input").click());
$("tpl-import-input").addEventListener("change", async () => {
  const file = $("tpl-import-input").files[0]; if (!file) return;
  if (file.size > 65536) {
    $("template-note").textContent = "Impor ditolak: file melebihi batas 64 KB."; return; }
  let payload;
  try { payload = JSON.parse(await file.text()); }
  catch (e) { $("template-note").textContent = "Impor ditolak: file bukan JSON sah."; return; }
  const r = await post("/api/templates/import", payload);
  $("template-note").textContent = r.ok === false
    ? "Impor ditolak: " + (r.error || "?") : "Impor berhasil: " + r.imported + " template.";
  $("tpl-import-input").value = ""; loadTemplates();
});

let prjEditId = null, prjActive = null, prjChatActive = null;
async function loadProjects() {
  const data = await api("/api/projects");
  const list = $("project-list"); list.replaceChildren();
  if (!data.projects.length)
    list.appendChild(el("p", "note", "Belum ada proyek. Buat proyek pertama di atas."));
  for (const prj of data.projects) {
    const card = el("article", "card");
    const head = el("header"); head.appendChild(el("h3", "", prj.name));
    head.appendChild(el("span", "badge warn",
      prj.source_count + " sumber · " + prj.chat_count + " chat"));
    card.appendChild(head);
    card.appendChild(el("p", "role", prj.instructions || "(tanpa instruksi)"));
    const row = el("div", "row");
    const open = el("button", "primary small", "Buka");
    open.addEventListener("click", () => openProject(prj.id));
    const edit = el("button", "small", "Ubah");
    edit.addEventListener("click", () => {
      prjEditId = prj.id; $("project-form-title").textContent = "Ubah proyek";
      $("prj-name").value = prj.name;
      $("prj-instructions").value = prj.instructions || "";
      $("btn-prj-cancel-edit").hidden = false; $("prj-name").focus(); });
    const del = el("button", "small", "Hapus");
    del.addEventListener("click", async () => {
      if (!confirm("Hapus proyek \u201c" + prj.name +
          "\u201d beserta sumber dan chat-nya?")) return;
      await post("/api/projects/delete", { id: prj.id });
      if (prjActive === prj.id) { prjActive = null; $("project-detail").hidden = true; }
      loadProjects(); });
    row.append(open, edit, del); card.appendChild(row); list.appendChild(card);
  }
}
async function openProject(id) {
  prjActive = id;
  const data = await api("/api/projects/detail?id=" + encodeURIComponent(id));
  if (!data.project) return;
  const prj = data.project;
  $("project-detail").hidden = false;
  $("project-detail-name").textContent = prj.name;
  $("project-detail-instructions").textContent =
    "Instruksi: " + (prj.instructions || "(kosong)");
  const sl = $("source-list"); sl.replaceChildren();
  if (!prj.sources.length)
    sl.appendChild(el("p", "note", "Belum ada sumber. Upload sumber pertama."));
  for (const src of prj.sources) {
    const row = el("div", "row");
    row.appendChild(el("span", "", src.name + " · " + src.size + " B · " + src.status));
    if (src.preview) { const img = document.createElement("img");
      img.src = src.preview; img.alt = "Pratinjau " + src.name;
      img.width = 44; img.height = 44; row.appendChild(img); }
    if (src.excerpt) row.appendChild(el("span", "note", src.excerpt));
    const del = el("button", "small", "Hapus sumber");
    del.addEventListener("click", async () => {
      await post("/api/projects/sources/delete",
        { project_id: id, source_id: src.id }); openProject(id); });
    row.appendChild(del); sl.appendChild(row);
  }
  const cl = $("project-chat-list"); cl.replaceChildren();
  for (const c of prj.chats) {
    const b = el("button", "small", c.title + " (" + c.message_count + ")");
    b.addEventListener("click", () => openProjectChat(c.id));
    cl.appendChild(b);
  }
  loadAgents();
  $("project-detail").scrollIntoView({ behavior: "smooth" });
}
async function openProjectChat(chatId) {
  prjChatActive = chatId;
  const data = await api("/api/projects/chat?project_id=" +
    encodeURIComponent(prjActive) + "&chat_id=" + encodeURIComponent(chatId));
  const box = $("project-messages"); box.replaceChildren();
  for (const m of (data.chat && data.chat.messages) || [])
    box.appendChild(msgNode(m.role, m.text, null));
}
$("project-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = { name: $("prj-name").value,
    instructions: $("prj-instructions").value };
  const r = prjEditId ? await post("/api/projects/update", { id: prjEditId, ...body })
                      : await post("/api/projects", body);
  $("project-note").textContent = r.ok === false ? "Gagal: " + (r.error || "?")
    : "Proyek tersimpan lokal.";
  if (r.ok !== false) { prjEditId = null; e.target.reset();
    $("project-form-title").textContent = "Buat proyek";
    $("btn-prj-cancel-edit").hidden = true; loadProjects(); }
});
$("btn-prj-cancel-edit").addEventListener("click", () => {
  prjEditId = null; $("project-form").reset();
  $("project-form-title").textContent = "Buat proyek";
  $("btn-prj-cancel-edit").hidden = true; });
$("btn-project-close").addEventListener("click", () => {
  $("project-detail").hidden = true; prjActive = null; prjChatActive = null; });
$("btn-source-upload").addEventListener("click", () => $("source-input").click());
$("source-input").addEventListener("change", async () => {
  const file = $("source-input").files[0]; if (!file || !prjActive) return;
  const isImg = /\.(png|jpe?g|webp)$/i.test(file.name);
  if (file.size > (isImg ? 512 * 1024 : 1024 * 1024)) {
    $("project-note").textContent = "Upload ditolak: file melebihi batas ukuran.";
    return; }
  const buf = new Uint8Array(await file.arrayBuffer());
  let bin = ""; for (let i = 0; i < buf.length; i += 32768)
    bin += String.fromCharCode.apply(null, buf.subarray(i, i + 32768));
  const r = await post("/api/projects/sources", { project_id: prjActive,
    filename: file.name, content_b64: btoa(bin) });
  $("project-note").textContent = r.ok === false
    ? "Upload ditolak: " + (r.error || "?")
    : "Sumber tersimpan: " + r.source.name + " (" + r.source.status + ").";
  $("source-input").value = ""; openProject(prjActive); loadProjects();
});
$("btn-project-chat-new").addEventListener("click", async () => {
  if (!prjActive) return;
  const r = await post("/api/projects/chats", { project_id: prjActive,
    title: $("project-chat-title").value });
  if (r.chat) { $("project-chat-title").value = "";
    await openProject(prjActive); openProjectChat(r.chat.id); }
});
function syncProjectSend() {
  const ready = !!$("project-chat-text").value.trim();
  $("btn-project-send").disabled = !ready;
  $("btn-project-send").title = ready ? "Kirim ke chat proyek"
    : "Isi pertanyaan dulu untuk mengaktifkan Kirim";
}
$("project-chat-text").addEventListener("input", syncProjectSend);
$("btn-project-send").addEventListener("click", (e) => busy(e.currentTarget, async () => {
  const text = $("project-chat-text").value.trim();
  if (!text || !prjActive) return;
  if (!prjChatActive) {
    const r = await post("/api/projects/chats",
      { project_id: prjActive, title: text.slice(0, 60) });
    prjChatActive = r.chat && r.chat.id;
  }
  const r = await post("/api/projects/chat", { project_id: prjActive,
    mentions: takeMentions("project"),
    chat_id: prjChatActive, message: text,
    reasoning_level: reasoningLevel() });
  $("project-chat-text").value = ""; syncProjectSend();
  if (r.ok === false) { $("project-note").textContent = "Gagal: " + (r.error || "?"); return; }
  await openProjectChat(prjChatActive);
}));

async function loadAgents() {
  if (!prjActive) return;
  const data = await api("/api/projects/agents?project_id=" +
    encodeURIComponent(prjActive));
  const list = $("agent-list"); list.replaceChildren();
  const detail = await api("/api/projects/detail?id=" + encodeURIComponent(prjActive));
  const sel = $("agent-sources"); sel.replaceChildren();
  for (const src of (detail.project && detail.project.sources) || []) {
    const o = el("option", "", src.name); o.value = src.id; sel.appendChild(o); }
  if (!(data.agents || []).length) {
    list.appendChild(el("p", "note", "Belum ada agent di proyek ini.")); return; }
  for (const a of data.agents) {
    const card = el("article", "card");
    const head = el("header"); head.appendChild(el("h3", "", a.name));
    head.appendChild(el("span", "badge warn", a.status));
    card.appendChild(head);
    card.appendChild(el("p", "role", a.role + " · " + a.charter));
    card.appendChild(el("p", "note", "Status: " + a.status + " — " +
      (a.status_reason || "") + " · izin " + a.permission +
      " · reasoning " + a.reasoning_level + " · " + a.honesty));
    if (a.active_task)
      card.appendChild(el("p", "note", "Tugas aktif: " + a.active_task));
    for (const m of a.messages || [])
      card.appendChild(msgNode(m.role, m.text, null));
    const row = el("div", "row");
    const task = document.createElement("input");
    task.type = "text"; task.maxLength = 2000;
    task.placeholder = "Uji satu tugas untuk agent…";
    task.setAttribute("aria-label", "Tugas uji agent " + a.name);
    const run = el("button", "primary small", "Tugaskan");
    run.addEventListener("click", async () => {
      const r = await post("/api/projects/agents/assign",
        { project_id: prjActive, agent_id: a.id, task: task.value });
      $("project-note").textContent = r.ok === false
        ? (r.status + ": " + (r.detail || r.error || ""))
        : "Hasil agent tercatat, menunggu QC terpisah.";
      loadAgents(); });
    const toggle = el("button", "small", a.enabled ? "Nonaktifkan" : "Aktifkan");
    toggle.addEventListener("click", async () => {
      await post("/api/projects/agents/update",
        { project_id: prjActive, agent_id: a.id, enabled: !a.enabled });
      loadAgents(); });
    const dup = el("button", "small", "Duplikat");
    dup.addEventListener("click", async () => {
      await post("/api/projects/agents/duplicate",
        { project_id: prjActive, agent_id: a.id }); loadAgents(); });
    const tpl = el("button", "small", "Simpan template");
    tpl.addEventListener("click", async () => {
      const r = await post("/api/projects/agents/save-template",
        { project_id: prjActive, agent_id: a.id });
      $("project-note").textContent = r.ok === false
        ? "Gagal: " + (r.error || "?")
        : "Agent tersimpan sebagai template kategori Worker."; });
    const del = el("button", "small", "Hapus");
    del.addEventListener("click", async () => {
      if (!confirm("Hapus agent \u201c" + a.name + "\u201d?")) return;
      await post("/api/projects/agents/delete",
        { project_id: prjActive, agent_id: a.id }); loadAgents(); });
    row.append(task, run, toggle, dup, tpl, del);
    card.appendChild(row); list.appendChild(card);
  }
}
function fillAgentForm(a) {
  $("agent-form").hidden = false;
  $("agent-name").value = a.name || ""; $("agent-role").value = a.role || "";
  $("agent-charter").value = a.charter || "";
  $("agent-reasoning").value = a.reasoning_level || "lokal";
  $("agent-permission").value = a.permission || "baca_saja";
  for (const o of $("agent-sources").options)
    o.selected = (a.source_ids || []).includes(o.value);
  for (const o of $("agent-plugins").options)
    o.selected = (a.plugins || []).includes(o.value);
  $("agent-skills").value = (a.skills || []).join(", ");
}
$("btn-agent-new").addEventListener("click", () => {
  fillAgentForm({}); $("agent-name").focus(); });
$("btn-agent-suggest").addEventListener("click", async () => {
  if (!prjActive) return;
  const r = await post("/api/projects/agents/suggest",
    { project_id: prjActive, need: $("agent-need").value });
  if (r.suggestion) { fillAgentForm(r.suggestion);
    $("agent-form-note").textContent = r.label; }
});
$("agent-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const r = await post("/api/projects/agents", {
    project_id: prjActive, name: $("agent-name").value,
    role: $("agent-role").value, charter: $("agent-charter").value,
    need: $("agent-need").value,
    source_ids: [...$("agent-sources").selectedOptions].map(o => o.value),
    skills: $("agent-skills").value.split(",").map(x => x.trim()).filter(Boolean),
    plugins: [...$("agent-plugins").selectedOptions].map(o => o.value),
    reasoning_level: $("agent-reasoning").value,
    permission: $("agent-permission").value });
  $("agent-form-note").textContent = r.ok === false
    ? "Gagal: " + (r.error || "?") : "Agent dibuat: " + r.agent.name;
  if (r.ok !== false) { e.target.reset(); e.target.hidden = true; loadAgents(); }
});

$("btn-project-search").addEventListener("click", async () => {
  if (!prjActive) return;
  const q = $("project-search").value.trim(); if (!q) return;
  const r = await api("/api/projects/search?project_id=" +
    encodeURIComponent(prjActive) + "&q=" + encodeURIComponent(q));
  const lines = [];
  for (const h of r.sources || []) lines.push("[" + h.source + "] " + h.snippet);
  for (const h of r.chats || [])
    lines.push("[sitasi chat \u201c" + h.chat_title + "\u201d (" + h.chat_id + ")] " + h.snippet);
  $("project-integration").textContent = lines.length
    ? lines.join(" · ") : "Tidak ditemukan di proyek ini.";
});
$("btn-project-summary").addEventListener("click", async () => {
  if (!prjActive) return;
  const r = await api("/api/projects/summary?id=" + encodeURIComponent(prjActive));
  const parts = [r.label, "versi konteks " + r.context_version,
    "keputusan: " + (r.decisions.map(d => d.text).join("; ") || "-"),
    "agent: " + (r.agents.map(a => a.name + " (" + a.status + ")").join(", ") || "-"),
    "jadwal: " + (r.schedules.map(x => x.name).join(", ") || "-"),
    "sumber: " + r.project.source_count];
  $("project-integration").textContent = parts.join(" · ");
});

const mentionState = { chat: [], project: [] };
function takeMentions(key) {
  const out = mentionState[key].map(m => ({ kind: m.kind, id: m.id }));
  mentionState[key] = []; renderMentionChips(key); return out;
}
function renderMentionChips(key) {
  const box = $(key === "chat" ? "mention-chips" : "project-mention-chips");
  box.replaceChildren();
  mentionState[key].forEach((m, i) => {
    const chip = el("button", "chip", "@" + m.name + " ×");
    chip.setAttribute("aria-label", "Hapus mention " + m.name);
    chip.addEventListener("click", () => {
      mentionState[key].splice(i, 1); renderMentionChips(key); });
    box.appendChild(chip);
  });
}
function attachMention(taId, pickerId, key, projectFn) {
  const ta = $(taId), picker = $(pickerId);
  let items = [], active = 0;
  async function refresh() {
    const before = ta.value.slice(0, ta.selectionStart);
    const m = before.match(/@([\w\- ]{0,40})$/);
    if (!m) { picker.hidden = true; return; }
    const pid = projectFn ? projectFn() : null;
    const data = await api("/api/mentions?q=" + encodeURIComponent(m[1].trim()) +
      (pid ? "&project_id=" + encodeURIComponent(pid) : ""));
    items = [];
    picker.replaceChildren();
    for (const [group, label] of [["agent", "Agent AI"],
        ["plugin", "Plugin MCP (terpisah, VPS)"], ["skill", "Skill"]]) {
      if (!data.groups[group].length) continue;
      picker.appendChild(el("p", "note", label));
      for (const item of data.groups[group]) {
        const idx = items.length; items.push(item);
        const b = el("button", "", "@" + item.name);
        b.setAttribute("role", "option");
        b.appendChild(el("span", "", item.detail + " · " + item.status));
        b.addEventListener("click", () => pick(idx));
        picker.appendChild(b);
      }
    }
    active = 0; picker.hidden = !items.length; mark();
  }
  function mark() {
    [...picker.querySelectorAll("button")].forEach((b, i) =>
      b.setAttribute("aria-selected", String(i === active)));
  }
  function pick(i) {
    const item = items[i]; if (!item) return;
    if (!mentionState[key].some(m => m.kind === item.kind && m.id === item.id))
      mentionState[key].push(item);
    renderMentionChips(key);
    const before = ta.value.slice(0, ta.selectionStart)
      .replace(/@[\w\- ]{0,40}$/, "@" + item.name + " ");
    ta.value = before + ta.value.slice(ta.selectionStart);
    picker.hidden = true; ta.focus();
    if (key === "chat") syncComposer();
  }
  ta.addEventListener("input", refresh);
  ta.addEventListener("keydown", (e) => {
    if (picker.hidden) return;
    if (e.key === "ArrowDown") { e.preventDefault();
      active = Math.min(items.length - 1, active + 1); mark(); }
    else if (e.key === "ArrowUp") { e.preventDefault();
      active = Math.max(0, active - 1); mark(); }
    else if (e.key === "Enter") { e.preventDefault(); pick(active); }
    else if (e.key === "Escape") picker.hidden = true;
  });
}
attachMention("chat-text", "mention-picker", "chat", null);
attachMention("project-chat-text", "project-mention-picker", "project",
  () => prjActive);

for (const [id, key, cls] of [["set-density","rusaai-density","density-padat"],
    ["set-motion","rusaai-motion","motion-kurangi"]]) {
  const sel = $(id), saved = localStorage.getItem(key);
  if (saved) sel.value = saved;
  document.body.classList.toggle(cls, sel.value === (id === "set-density" ? "padat" : "kurangi"));
  sel.addEventListener("change", () => {
    localStorage.setItem(key, sel.value);
    document.body.classList.toggle(cls, sel.value === (id === "set-density" ? "padat" : "kurangi"));
  });
}
document.querySelector(".composer").addEventListener("dragover", e => e.preventDefault());
document.querySelector(".composer").addEventListener("drop", e => {
  e.preventDefault();
  const file = e.dataTransfer.files[0]; if (!file) return;
  const dt = new DataTransfer(); dt.items.add(file);
  $("attach-input").files = dt.files;
  $("attach-input").dispatchEvent(new Event("change"));
});

async function loadRightPanel() {
  const fill = (id, items) => { const ul = $(id); ul.replaceChildren();
    for (const t of items.length ? items : ["—"]) ul.appendChild(el("li", "", t)); };
  try {
    const [w, pr, h] = await Promise.all([api("/api/workers"), api("/api/projects"), api("/api/health")]);
    fill("rp-tasks", (w.tasks || []).slice(-8).reverse().map(t =>
      t.state + " · " + String(t.title || t.task || t.id).slice(0, 90) +
      (t.waiting_for ? " · menunggu " + t.waiting_for : "")));
    const src = [];
    for (const p of pr.projects || []) {
      const d = await api("/api/projects/detail?id=" + encodeURIComponent(p.id));
      for (const s of (d.project && d.project.sources) || [])
        src.push(p.name + " · " + s.name + " · " + s.status +
          (s.page_count ? " · " + s.page_count + " halaman" : ""));
    }
    fill("rp-sources", src.slice(0, 12));
    fill("rp-status", [
      "RusaAi lokal: " + (h.rusaai && h.rusaai.ok ? "SEHAT" : "PERLU PERHATIAN"),
      "Verity MCP (VPS): " + ((h.deployment || {}).verity_mcp || {}).status,
      "Studio MCP (VPS): " + ((h.deployment || {}).zero_cost_studio_mcp || {}).status,
      "Model lokal: " + (h.model_local || {}).status,
      "Model besar: " + (h.big_model || {}).status,
      "Mode Flow VPS: " + ((h.flow || {}).vps_status || "NOT VERIFIED")]);
  } catch (e) { fill("rp-status", ["Gagal memuat status: " + e.message]); }
}
function setRightPanel(open) {
  $("right-panel").hidden = !open;
  document.querySelector(".chat-layout").classList.toggle("panel-open", open);
  $("btn-right-panel").setAttribute("aria-expanded", String(open));
  try { localStorage.setItem("rusaai-right-panel", open ? "1" : "0"); } catch (e) {}
  if (open) loadRightPanel();
}
$("btn-right-panel").addEventListener("click", () => setRightPanel($("right-panel").hidden));
$("btn-right-refresh").addEventListener("click", loadRightPanel);
try { if (localStorage.getItem("rusaai-right-panel") === "1") setRightPanel(true); } catch (e) {}
