const $ = (id) => document.getElementById(id),
  main = document.querySelector("main");
let csrf,
  account,
  connection,
  draft,
  plan,
  generation = 0,
  queue = false,
  cursor = "",
  next,
  search = 0;
async function api(path, data, method = data ? "POST" : "GET", key = "") {
  const epoch = generation;
  const r = await fetch(path === "unlock" ? "/unlock" : "/v1/" + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      "X-CSRF": csrf || "",
      "X-Account": account || "",
      "Idempotency-Key": key,
    },
    body: JSON.stringify(data),
  });
  const body = await r.json();
  if (epoch !== generation) throw new Error("");
  if (!r.ok) throw new Error(body.code);
  return body;
}
function report(e) {
  if (e.message) $("msg").textContent = e.message;
}
function bind(id, fn, event = "onclick") {
  $(id)[event] = async () => {
    try {
      $("msg").textContent = "";
      await fn();
    } catch (e) {
      report(e);
    }
  };
}
function clearPlan() {
  plan = null;
  $("review").hidden = true;
  $("content").textContent = "";
}
function clearAccount() {
  generation++;
  search++;
  clearPlan();
  draft = connection = null;
  cursor = "";
  queue = false;
  for (const id of ["note", "query", "filter", "alias"]) $(id).value = "";
  for (const id of ["pages", "jobs", "summary", "drafts", "version", "mode"])
    $(id).replaceChildren();
  $("desk").hidden = true;
}
async function init() {
  const a = await api("accounts");
  csrf = a.csrf;
  account = a.active;
  $("login").hidden = true;
  main.hidden = false;
  $("lock").hidden = false;
  $("accounts").replaceChildren(
    new Option("Pilih akun", ""),
    ...a.accounts.map((x) => new Option(x.alias, x.account_id)),
  );
  $("accounts").value = account || "";
  $("connect").disabled = !a.simulation;
  if (!account) return;
  $("desk").hidden = false;
  await overview();
  await historyPage();
}
async function overview() {
  const o = await api("overview");
  $("drafts").replaceChildren(
    new Option("Draf baru", ""),
    ...o.drafts.map(
      (d) =>
        new Option(d.draft_id.slice(0, 8) + " · v" + d.version, d.draft_id),
    ),
  );
  $("drafts").value = draft?.draft_id || "";
  connection = o.connections.find((x) => x.enabled)?.connection_id;
  $("mode").textContent = connection
    ? "Simulasi · demo · baca dan tambah"
    : "Offline · data lokal";
  $("searchbox").hidden = $("revoke").hidden = !connection;
  $("connect").hidden = !!connection;
}
async function switchTo(id) {
  clearAccount();
  await api("switch", { account_id: id });
  await init();
}
bind("enter", async () => {
  const pin = $("pin").value;
  $("pin").value = "";
  await api("unlock", { pin });
  await init();
});
bind("lock", async () => {
  clearAccount();
  main.hidden = true;
  $("accounts").replaceChildren();
  await api("lock", {});
  location.reload();
});
window.onpagehide = () => {
  clearAccount();
  main.hidden = true;
  $("accounts").replaceChildren();
};
window.onpageshow = (e) => {
  if (e.persisted) location.reload();
};
bind(
  "accounts",
  async () => {
    const id = $("accounts").value;
    if (
      !id ||
      (queue && !confirm("Antrean tetap berjalan pada akun asal. Lanjut?"))
    ) {
      $("accounts").value = account || "";
      return;
    }
    await switchTo(id);
  },
  "onchange",
);
bind("add", async () => {
  if (queue && !confirm("Antrean tetap berjalan. Lanjut?")) return;
  await switchTo(
    (await api("accounts", { alias: $("alias").value })).account_id,
  );
});
bind(
  "drafts",
  async () => {
    clearPlan();
    const id = $("drafts").value;
    draft = id ? await api("drafts/" + id) : null;
    $("note").value = draft?.text || "";
    $("version").textContent = draft ? "v" + draft.version : "";
  },
  "onchange",
);
bind(
  "note",
  () => {
    clearPlan();
    $("version").textContent = "Belum disimpan";
  },
  "oninput",
);
bind("save", async () => {
  const text = $("note").value;
  draft = draft
    ? await api(
        "drafts/" + draft.draft_id,
        { base_version: draft.version, text },
        "PUT",
      )
    : await api("drafts", { account_id: account, text });
  clearPlan();
  $("version").textContent = "Tersimpan · v" + draft.version;
  await overview();
});
bind("export", () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([$("note").value], { type: "text/plain" }),
  );
  link.download = "catatan.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});
bind("connect", async () => {
  await api("connections", { account_id: account, provider: "sim" });
  await overview();
});
bind("revoke", async () => {
  await api("connections/" + connection + "/revoke", {});
  search++;
  $("pages").replaceChildren();
  clearPlan();
  await overview();
});
bind("find", async () => {
  const id = ++search;
  const r = await api("search", {
    connection_id: connection,
    query: $("query").value,
  });
  if (search !== id) return;
  $("pages").replaceChildren(
    ...r.results.map(
      (p) =>
        new Option([p.title, p.workspace_id, p.page_id].join(" · "), p.page_id),
    ),
  );
});
bind("preview", async () => {
  if (!draft || $("version").textContent.startsWith("Belum"))
    throw Error("Simpan draf dahulu");
  plan = await api("plans", {
    account_id: account,
    connection_id: connection,
    draft_id: draft.draft_id,
    version: draft.version,
    page_id: $("pages").value,
    operation: "append_note",
  });
  $("content").textContent =
    [
      $("accounts").selectedOptions[0].text,
      plan.title,
      plan.workspace_id,
      plan.page_id,
    ].join(" · ") +
    "\n\n" +
    plan.preview;
  $("review").hidden = false;
  countdown();
});
function countdown() {
  if (plan) {
    const s = Math.ceil((Date.parse(plan.expires_at) - Date.now()) / 1000);
    $("remaining").textContent = Math.max(0, s) + " detik";
    $("approve").disabled = s <= 0;
  }
}
setInterval(countdown, 500);
bind("approve", async () => {
  await api(
    "plans/" + plan.plan_id + "/approve",
    { fingerprint: plan.fingerprint },
    "POST",
    plan.plan_id,
  );
  clearPlan();
  cursor = "";
  await historyPage();
});
bind("reject", async () => {
  await api("plans/" + plan.plan_id + "/reject", {});
  clearPlan();
});
async function historyPage() {
  const r = await api(
    "jobs?account_id=" +
      account +
      "&cursor=" +
      (cursor || "9223372036854775807"),
  );
  next = r.cursor;
  $("more").hidden = !next;
  if (!cursor) queue = r.jobs.some((j) => j.state === "QUEUED");
  $("summary").textContent =
    $("drafts").length -
    1 +
    " draf · " +
    r.jobs.filter((j) => j.state === "UNKNOWN").length +
    " belum pasti di halaman ini";
  $("jobs").replaceChildren();
  for (const j of r.jobs.filter((j) =>
    j.state.includes($("filter").value.toUpperCase()),
  )) {
    const row = document.createElement("article");
    row.textContent =
      [j.state, j.reason, new Date(j.updated_at).toLocaleString()].join(" ") +
      " ";
    if (j.result_url) {
      const link = document.createElement("a");
      link.textContent = "Bukti simulasi";
      link.href = j.result_url;
      link.onclick = (e) => {
        e.preventDefault();
        row.textContent = j.result_url;
      };
      row.append(link);
    }
    const action = { QUEUED: "cancel", UNKNOWN: "reconcile" }[j.state];
    if (action) {
      const btn = document.createElement("button");
      btn.textContent = action === "cancel" ? "Batalkan" : "Periksa hasil";
      btn.onclick = () =>
        api("jobs/" + j.job_id + "/" + action, {})
          .then(historyPage)
          .catch(report);
      row.append(btn);
    }
    $("jobs").append(row);
  }
  if (!$("jobs").children.length)
    $("jobs").textContent = "Belum ada hasil. Tinjau draf atau reset filter.";
}
bind("filter", historyPage, "oninput");
bind("reset", () => {
  $("filter").value = "";
  cursor = "";
  return historyPage();
});
bind("more", () => {
  cursor = next;
  return historyPage();
});
bind("latest", () => {
  cursor = "";
  return historyPage();
});
setInterval(() => {
  if (account && !$("desk").hidden && !cursor) historyPage().catch(report);
}, 2500);
init().catch((e) => {
  if (e.message !== "SESSION_EXPIRED") report(e);
});
bind("rename", async () => {
  if (!account) throw Error("Pilih akun dahulu");
  const alias = $("alias").value;
  await api("accounts/" + account, { alias }, "PUT");
  $("accounts").selectedOptions[0].text = alias;
  $("alias").value = "";
  clearPlan();
});
