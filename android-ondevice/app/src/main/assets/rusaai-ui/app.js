"use strict";
/* RusaAi UI sederhana — papan kendali & perancang.
   Status jujur: akun/plugin katalog awal BELUM terhubung ke platform nyata.
   Data tersimpan lokal di browser (localStorage), bukan bukti koneksi. */

const STORAGE_KEY = "rusaai-ui-v1";

const QUICK_ACTIONS = [
  { id: "dokumen", label: "Buat dokumen", prompt: "Buatkan dokumen tentang ", icon: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M9 13h6M9 17h6"/>' },
  { id: "analisis", label: "Analisis", prompt: "Analisis data berikut: ", icon: '<path d="M12 3a4 4 0 0 1 4 4c2.5.5 4 2.6 4 5a5 5 0 0 1-3 4.6V19a2 2 0 0 1-2 2h-3V3z"/><path d="M12 3a4 4 0 0 0-4 4c-2.5.5-4 2.6-4 5a5 5 0 0 0 3 4.6V19a2 2 0 0 0 2 2h3"/>' },
  { id: "coding", label: "Coding", prompt: "Bantu coding: ", icon: '<path d="m8 8-4 4 4 4M16 8l4 4-4 4"/>' },
  { id: "belajar", label: "Belajar", prompt: "Jelaskan dengan sederhana: ", icon: '<path d="M12 4 2 9l10 5 10-5z"/><path d="M6 11.5V16c0 1.7 2.7 3 6 3s6-1.3 6-3v-4.5M22 9v5"/>' },
];

/* Katalog awal — label jelas: belum terhubung, nonaktif bawaan. */
const DEFAULT_STATE = {
  accounts: [
    { id: "acc-yt-ip", platform: "YouTube", name: "Robo-Nara @Robo-Nara", group: "IP", connected: false },
    { id: "acc-tt-ip", platform: "TikTok", name: "@dragnodoom", group: "IP", connected: false },
    { id: "acc-yt-aff", platform: "YouTube", name: "@Youffiliaters-iD", group: "Affiliate", connected: false },
    { id: "acc-tt-aff", platform: "TikTok", name: "@greedisgood78", group: "Affiliate", connected: false },
    { id: "acc-fb-aff", platform: "Facebook", name: "Relffiliaters ID", group: "Affiliate", connected: false },
    { id: "acc-shopee", platform: "Shopee Affiliate", name: "rasoccky", group: "Affiliate", connected: false },
    { id: "acc-github", platform: "GitHub", name: "StrategyG", group: "Pengembangan", connected: false },
    { id: "acc-drive", platform: "Google Drive", name: "Akun utama", group: "Pengembangan", connected: false },
  ],
  plugins: [
    { id: "plg-youtube", name: "YouTube", desc: "Kelola channel, video, dan katalog.", enabled: false },
    { id: "plg-tiktok", name: "TikTok", desc: "Penemuan dan mirror konten.", enabled: false },
    { id: "plg-facebook", name: "Facebook", desc: "Page, Reels, dan one-klik produk.", enabled: false },
    { id: "plg-instagram", name: "Instagram", desc: "Reels dan katalog produk.", enabled: false },
    { id: "plg-shopee", name: "Shopee Affiliate", desc: "Tautan produk dan laporan komisi.", enabled: false },
    { id: "plg-github", name: "GitHub", desc: "Repository, PR, dan CI.", enabled: false },
    { id: "plg-bi", name: "RusaAi BI", desc: "Analisis bisnis seller (76 tool MCP).", enabled: false },
    { id: "plg-room", name: "RusaAi Room", desc: "Rapat multi-AI (RAPAT).", enabled: false },
    { id: "plg-drive", name: "Google Drive", desc: "File dan aset produksi.", enabled: false },
    { id: "plg-notion", name: "Notion", desc: "Catatan dan dokumen IP.", enabled: false },
    { id: "plg-gmail", name: "Gmail", desc: "Email dan notifikasi akun.", enabled: false },
    { id: "plg-capcut", name: "CapCut + Flow", desc: "Produksi video dalam cap kredit.", enabled: false },
  ],
  templates: [
    {
      id: "tpl-affiliate", name: "Konten Affiliate Harian",
      desc: "Satu video affiliate per hari: problem, reaksi, solusi, tautan resmi.",
      plugins: ["plg-shopee", "plg-youtube", "plg-facebook"],
      steps: ["Pilih produk dan tautan resmi", "Buat video problem–reaksi–solusi", "QC kritis 100%", "Minta persetujuan publish per batch", "Publish dan pasang tautan", "Catat klik/pesanan/komisi"],
    },
    {
      id: "tpl-ip", name: "Produksi IP",
      desc: "Episode IP dari keyframe sampai QC, dalam cap kredit.",
      plugins: ["plg-capcut", "plg-youtube", "plg-notion"],
      steps: ["Keyframe lolos QC dulu", "Cek saldo live dan cap", "Generate klip maks 20 kredit/klip", "QC disk per klip", "Susun dan verifikasi", "Minta persetujuan publish"],
    },
    {
      id: "tpl-seller", name: "Pilot Seller",
      desc: "Diagnosis kebocoran profit seller, maks 3 SKU, bukti dulu.",
      plugins: ["plg-bi", "plg-shopee"],
      steps: ["Pertanyaan masalah dulu", "Kumpulkan data seller", "Rekonsiliasi profit", "Rekomendasi maks 3 SKU", "Pastikan keputusan dijalankan", "Ukur hasil"],
    },
  ],
  projects: [],
  settings: { dark: false, notif: true },
  chat: [],
};

let state = loadState();
let activeQuick = null;
let attachments = [];

function loadState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return Object.assign(structuredClone(DEFAULT_STATE), JSON.parse(raw));
  } catch (e) { /* abaikan, pakai katalog awal */ }
  return structuredClone(DEFAULT_STATE);
}
function saveState() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (e) { /* penyimpanan penuh/diblokir */ }
}
function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function pluginName(id) {
  const p = state.plugins.find((x) => x.id === id);
  return p ? p.name : id;
}

/* ---------- Tab ---------- */
function switchTab(tab) {
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("is-active", b.dataset.tab === tab));
  ["chat", "project", "cloud", "setelan"].forEach((t) => {
    document.getElementById("panel-" + t).hidden = t !== tab;
  });
  document.getElementById("composer").hidden = tab !== "chat";
  window.scrollTo({ top: 0 });
}
document.querySelectorAll(".nav-item").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));

/* ---------- Chat ---------- */
const promptInput = document.getElementById("promptInput");
const chatLog = document.getElementById("chatLog");

function renderQuick() {
  document.getElementById("quickGrid").innerHTML = QUICK_ACTIONS.map((q) =>
    '<button type="button" class="quick-btn' + (activeQuick === q.id ? " is-active" : "") + '" data-quick="' + q.id + '">' +
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + q.icon + "</svg>" +
    "<span>" + esc(q.label) + "</span></button>"
  ).join("");
  document.querySelectorAll("[data-quick]").forEach((b) => b.addEventListener("click", () => {
    const q = QUICK_ACTIONS.find((x) => x.id === b.dataset.quick);
    activeQuick = q.id;
    promptInput.value = q.prompt;
    autoGrow();
    renderQuick();
    promptInput.focus();
  }));
}
function renderChat() {
  chatLog.innerHTML = state.chat.map((m) =>
    '<div class="msg ' + (m.role === "user" ? "msg-user" : "msg-bot") + '">' + esc(m.text) + "</div>"
  ).join("");
}
function autoGrow() {
  promptInput.style.height = "auto";
  promptInput.style.height = Math.min(promptInput.scrollHeight, 140) + "px";
}
promptInput.addEventListener("input", autoGrow);
promptInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});
document.getElementById("sendBtn").addEventListener("click", sendMessage);

function sendMessage() {
  const text = promptInput.value.trim();
  if (!text && attachments.length === 0) return;
  const full = text + (attachments.length ? "\nLampiran: " + attachments.join(", ") : "");
  state.chat.push({ role: "user", text: full });
  const activePlugins = state.plugins.filter((p) => p.enabled).length;
  const reply =
    "Pesan diterima" + (activeQuick ? " (mode " + QUICK_ACTIONS.find((q) => q.id === activeQuick).label + ")" : "") + ".\n" +
    "Status jujur: RusaAi UI ini papan kendali dan perancang — " +
    state.accounts.filter((a) => a.connected).length + "/" + state.accounts.length + " akun terhubung, " +
    activePlugins + "/" + state.plugins.length + " plugin MCP aktif. " +
    "Pekerjaan nyata dijalankan sesudah plugin terkait diaktifkan dan akun terhubung atas izin Anda di tab Cloud.";
  state.chat.push({ role: "bot", text: reply });
  promptInput.value = "";
  attachments = [];
  renderAttachments();
  autoGrow();
  renderChat();
  saveState();
  chatLog.lastElementChild && chatLog.lastElementChild.scrollIntoView({ behavior: "smooth", block: "end" });
}

const attachInput = document.getElementById("attachInput");
document.getElementById("attachBtn").addEventListener("click", () => attachInput.click());
attachInput.addEventListener("change", () => {
  attachments = Array.from(attachInput.files).map((f) => f.name);
  renderAttachments();
});
function renderAttachments() {
  document.getElementById("attachList").innerHTML =
    attachments.map((n) => '<span class="tag">' + esc(n) + "</span>").join("");
}
document.getElementById("micBtn").addEventListener("click", () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    state.chat.push({ role: "bot", text: "Mikrofon: pengenalan suara tidak tersedia di browser ini. Silakan ketik pesan Anda." });
    renderChat(); saveState();
    return;
  }
  const rec = new SR();
  rec.lang = "id-ID";
  rec.onresult = (e) => {
    promptInput.value += e.results[0][0].transcript;
    autoGrow();
  };
  rec.start();
});

/* ---------- Project & Template ---------- */
function renderTemplates() {
  document.getElementById("templateList").innerHTML = state.templates.map((t) =>
    '<div class="item"><div class="item-head"><span class="item-title">' + esc(t.name) + "</span>" +
    '<button type="button" class="btn btn-primary btn-sm" data-start="' + t.id + '">Mulai project</button></div>' +
    '<p class="muted small" style="margin:8px 0 0">' + esc(t.desc) + "</p>" +
    '<div class="tag-row">' + t.plugins.map((id) => '<span class="tag">' + esc(pluginName(id)) + "</span>").join("") +
    '<span class="tag">' + t.steps.length + " langkah</span></div></div>"
  ).join("") || '<p class="muted">Belum ada template.</p>';
  document.querySelectorAll("[data-start]").forEach((b) => b.addEventListener("click", () => startProject(b.dataset.start)));
}
function startProject(templateId) {
  const t = state.templates.find((x) => x.id === templateId);
  if (!t) return;
  openForm("Mulai project", [
    { name: "name", label: "Nama project", value: t.name },
  ], (vals) => {
    state.projects.unshift({
      id: "prj-" + Date.now(),
      name: vals.name || t.name,
      template: t.name,
      plugins: t.plugins.slice(),
      steps: t.steps.map((s) => ({ text: s, done: false })),
    });
    saveState();
    renderProjects();
  });
}
function renderProjects() {
  document.getElementById("projectList").innerHTML = state.projects.map((p) => {
    const done = p.steps.filter((s) => s.done).length;
    const pct = p.steps.length ? Math.round((done / p.steps.length) * 100) : 0;
    return '<div class="item"><div class="item-head"><span class="item-title">' + esc(p.name) + "</span>" +
      '<span class="badge' + (pct === 100 ? " badge-on" : "") + '">' + (pct === 100 ? "Selesai" : "Berjalan") + " " + done + "/" + p.steps.length + "</span></div>" +
      '<div class="muted small">Template: ' + esc(p.template) + "</div>" +
      '<div class="tag-row">' + p.plugins.map((id) => '<span class="tag">' + esc(pluginName(id)) + "</span>").join("") + "</div>" +
      '<div class="progress"><div style="width:' + pct + '%"></div></div>' +
      p.steps.map((s, i) =>
        '<label class="check-item' + (s.done ? " done" : "") + '"><input type="checkbox" data-step="' + p.id + ":" + i + '"' + (s.done ? " checked" : "") + "><span>" + esc(s.text) + "</span></label>"
      ).join("") +
      '<button type="button" class="btn btn-ghost btn-sm" data-del-project="' + p.id + '">Hapus project</button></div>';
  }).join("") || '<p class="muted">Belum ada project berjalan. Mulai dari template di atas.</p>';
  document.querySelectorAll("[data-step]").forEach((c) => c.addEventListener("change", () => {
    const [pid, idx] = c.dataset.step.split(":");
    const p = state.projects.find((x) => x.id === pid);
    if (p) { p.steps[Number(idx)].done = c.checked; saveState(); renderProjects(); }
  }));
  document.querySelectorAll("[data-del-project]").forEach((b) => b.addEventListener("click", () => {
    state.projects = state.projects.filter((x) => x.id !== b.dataset.delProject);
    saveState(); renderProjects();
  }));
}
document.getElementById("newTemplateBtn").addEventListener("click", () => {
  openForm("Buat template baru", [
    { name: "name", label: "Nama template", value: "" },
    { name: "desc", label: "Keterangan singkat", value: "" },
    { name: "steps", label: "Langkah kerja (satu per baris)", value: "", textarea: true },
  ], (vals) => {
    if (!vals.name.trim()) return;
    state.templates.push({
      id: "tpl-" + Date.now(),
      name: vals.name.trim(),
      desc: vals.desc.trim(),
      plugins: state.plugins.filter((p) => p.enabled).map((p) => p.id),
      steps: vals.steps.split("\n").map((s) => s.trim()).filter(Boolean),
    });
    saveState();
    renderTemplates();
  });
});

/* ---------- Cloud: akun & plugin ---------- */
function renderAccounts() {
  document.getElementById("accountList").innerHTML = state.accounts.map((a) =>
    '<div class="item"><div class="item-head"><span class="item-title">' + esc(a.platform) + "</span>" +
    '<span class="badge' + (a.connected ? " badge-on" : "") + '">' + (a.connected ? "Terhubung" : "Belum terhubung") + "</span></div>" +
    '<div class="muted small">' + esc(a.name) + " · " + esc(a.group) + "</div>" +
    '<div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap">' +
    '<button type="button" class="btn btn-sm" data-edit-account="' + a.id + '">Ubah</button>' +
    '<button type="button" class="btn btn-ghost btn-sm" data-del-account="' + a.id + '">Hapus</button></div></div>'
  ).join("") || '<p class="muted">Belum ada akun terdaftar.</p>';
  document.querySelectorAll("[data-del-account]").forEach((b) => b.addEventListener("click", () => {
    state.accounts = state.accounts.filter((x) => x.id !== b.dataset.delAccount);
    saveState(); renderAccounts(); renderSummary();
  }));
  document.querySelectorAll("[data-edit-account]").forEach((b) => b.addEventListener("click", () => {
    const a = state.accounts.find((x) => x.id === b.dataset.editAccount);
    if (!a) return;
    openForm("Ubah akun", [
      { name: "platform", label: "Platform", value: a.platform },
      { name: "name", label: "Nama akun", value: a.name },
      { name: "group", label: "Kelompok (IP/Affiliate/Pengembangan)", value: a.group },
    ], (vals) => {
      Object.assign(a, { platform: vals.platform, name: vals.name, group: vals.group });
      saveState(); renderAccounts(); renderSummary();
    });
  }));
}
document.getElementById("newAccountBtn").addEventListener("click", () => {
  openForm("Tambah akun", [
    { name: "platform", label: "Platform", value: "" },
    { name: "name", label: "Nama akun", value: "" },
    { name: "group", label: "Kelompok (IP/Affiliate/Pengembangan)", value: "Affiliate" },
  ], (vals) => {
    if (!vals.platform.trim() || !vals.name.trim()) return;
    state.accounts.push({
      id: "acc-" + Date.now(), platform: vals.platform.trim(),
      name: vals.name.trim(), group: vals.group.trim() || "Lainnya", connected: false,
    });
    saveState(); renderAccounts(); renderSummary();
  });
});
function renderPlugins() {
  document.getElementById("pluginList").innerHTML = state.plugins.map((p) =>
    '<div class="item"><div class="row-between"><span><span class="item-title">' + esc(p.name) + "</span><br>" +
    '<small class="muted">' + esc(p.desc) + "</small><br>" +
    '<span class="badge' + (p.enabled ? " badge-on" : "") + '" style="margin-top:6px;display:inline-block">' +
    (p.enabled ? "Aktif atas izin Anda — koneksi platform menunggu OAuth" : "Nonaktif — belum terhubung") + "</span></span>" +
    '<input type="checkbox" class="switch" data-plugin="' + p.id + '"' + (p.enabled ? " checked" : "") + ' aria-label="Aktifkan plugin ' + esc(p.name) + '"></div></div>'
  ).join("");
  document.querySelectorAll("[data-plugin]").forEach((c) => c.addEventListener("change", () => {
    const p = state.plugins.find((x) => x.id === c.dataset.plugin);
    if (p) { p.enabled = c.checked; saveState(); renderPlugins(); renderSummary(); }
  }));
}

/* ---------- Setelan ---------- */
function renderSummary() {
  const accOn = state.accounts.filter((a) => a.connected).length;
  const plgOn = state.plugins.filter((p) => p.enabled).length;
  document.getElementById("connectionSummary").innerHTML =
    '<div class="row-between"><span>Akun terhubung</span><strong>' + accOn + "/" + state.accounts.length + "</strong></div>" +
    '<div class="row-between"><span>Plugin MCP aktif</span><strong>' + plgOn + "/" + state.plugins.length + "</strong></div>" +
    '<div class="row-between"><span>Template</span><strong>' + state.templates.length + "</strong></div>" +
    '<div class="row-between"><span>Project berjalan</span><strong>' + state.projects.length + "</strong></div>";
  const pending = accOn < state.accounts.length || plgOn < state.plugins.length;
  document.getElementById("bellDot").hidden = !(state.settings.notif && pending);
}
const darkToggle = document.getElementById("darkToggle");
const notifToggle = document.getElementById("notifToggle");
darkToggle.addEventListener("change", () => {
  state.settings.dark = darkToggle.checked;
  document.body.classList.toggle("dark", state.settings.dark);
  saveState();
});
notifToggle.addEventListener("change", () => {
  state.settings.notif = notifToggle.checked;
  saveState(); renderSummary();
});
document.getElementById("bellBtn").addEventListener("click", () => switchTab("setelan"));

/* ---------- Dialog form sederhana ---------- */
const dialog = document.getElementById("formDialog");
let dialogCallback = null;
function openForm(title, fields, onSubmit) {
  document.getElementById("formDialogTitle").textContent = title;
  document.getElementById("formDialogBody").innerHTML = fields.map((f) =>
    '<div class="field"><label for="field-' + f.name + '">' + esc(f.label) + "</label>" +
    (f.textarea
      ? '<textarea id="field-' + f.name + '" name="' + f.name + '" rows="5">' + esc(f.value || "") + "</textarea>"
      : '<input id="field-' + f.name + '" name="' + f.name + '" value="' + esc(f.value || "") + '">') +
    "</div>"
  ).join("");
  dialogCallback = (vals) => onSubmit(vals);
  dialog.showModal();
}
document.getElementById("formDialogForm").addEventListener("submit", (e) => {
  if (e.submitter && e.submitter.value === "ok" && dialogCallback) {
    const vals = {};
    new FormData(e.target).forEach((v, k) => { vals[k] = String(v); });
    dialogCallback(vals);
  }
  dialogCallback = null;
});

/* ---------- Inisialisasi ---------- */
document.body.classList.toggle("dark", !!state.settings.dark);
darkToggle.checked = !!state.settings.dark;
notifToggle.checked = !!state.settings.notif;
renderQuick();
renderChat();
renderTemplates();
renderProjects();
renderAccounts();
renderPlugins();
renderSummary();
