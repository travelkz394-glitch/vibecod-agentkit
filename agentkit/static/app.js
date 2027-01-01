"use strict";
const $ = id => document.getElementById(id);
const I18N = {
  en: {overview:"Overview",agents:"Agents",tasks:"Tasks",memory:"Memory",quotas:"Usage & limits",events:"Audit log",local:"Local workspace",noexec:"No model execution",workspace:"WORKSPACE",refresh:"Refresh",disconnect:"Disconnect",connectTitle:"Connect to your local workspace",connectHint:"Enter the AGENTKIT_TOKEN from your terminal. It will be kept only in this page's memory.",token:"Access token",connect:"Connect",search:"Search notes",add:"Add",prev:"Previous",next:"Next",save:"Save",cancel:"Cancel",edit:"Edit",delete:"Delete",loading:"Loading…",empty:"No records yet.",emptyQuota:"No observations. Provider limits are unknown until reported.",recentAgents:"Recent agents",recentTasks:"Recent tasks",usageSnapshots:"Usage snapshots",recentEvents:"Recent events",recentActivity:"Recent activity"},
  ru: {overview:"Обзор",agents:"Агенты",tasks:"Задачи",memory:"Память",quotas:"Лимиты и расходы",events:"Журнал",local:"Локальное пространство",noexec:"Без запуска моделей",workspace:"РАБОЧЕЕ ПРОСТРАНСТВО",refresh:"Обновить",disconnect:"Отключиться",connectTitle:"Подключение к локальному пространству",connectHint:"Введите AGENTKIT_TOKEN из терминала. Он хранится только в памяти этой страницы.",token:"Токен доступа",connect:"Подключить",search:"Поиск заметок",add:"Добавить",prev:"Назад",next:"Вперёд",save:"Сохранить",cancel:"Отмена",edit:"Изменить",delete:"Удалить",loading:"Загрузка…",empty:"Записей пока нет.",emptyQuota:"Наблюдений нет. Лимиты неизвестны, пока их не передали.",recentAgents:"Агенты",recentTasks:"Задачи",usageSnapshots:"Снимки лимитов",recentEvents:"События",recentActivity:"Последняя активность"}
};
let lang = "en", token = "", tab = "overview", offset = 0, rows = [], generation = 0;
const size = 25;
const t = key => (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key;
const headings = () => ({overview:t("overview"),agents:t("agents"),tasks:t("tasks"),memory:t("memory"),quotas:t("quotas"),events:t("events")});
function element(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = String(text); if (cls) e.className = cls; return e; }
function notice(s) { $("notice").textContent = s; }
async function api(path, method = "GET", data) {
  const headers = { Authorization: "Bearer " + token };
  if (data !== undefined) headers["Content-Type"] = "application/json";
  const r = await fetch("/api/" + path, { method, headers, body: data === undefined ? undefined : JSON.stringify(data), cache: "no-store" });
  if (!r.ok) { let detail; try { detail = (await r.json()).detail; } catch {} throw Error(typeof detail === "string" ? detail : "Request failed (" + r.status + ")"); }
  return r.status === 204 ? null : r.json();
}
function button(label, fn) { const b = element("button", label); b.type = "button"; b.addEventListener("click", fn); return b; }
function listTable(headers, records, action) {
  const table = element("table"), head = element("thead"), hr = element("tr");
  for (const h of headers) hr.append(element("th", h[0]));
  if (action) hr.append(element("th", ""));
  head.append(hr); table.append(head);
  const body = element("tbody");
  for (const r of records) {
    const tr = element("tr");
    for (const [, field] of headers) tr.append(element("td", typeof field === "function" ? field(r) : (r[field] ?? "—")));
    if (action) { const td = element("td"); action(td, r); tr.append(td); }
    body.append(tr);
  }
  table.append(body); return table;
}
function elapsed(r) { if (!r) return "Unknown"; return new Date(r).toLocaleString(lang === "ru" ? "ru-RU" : "en-US"); }
function tables() {
  return {
    agents: [["Agent", "id"], ["Name", "name"], ["Reported status", "status"], ["Reported at", r => elapsed(r.updated_at)]],
    tasks: [["Task", "title"], ["Assigned", "agent_id"], ["Status", r => r.cancel_requested ? "cancelled" : r.status], ["Progress", r => r.progress + "%"], ["Version", "version"], ["Lease", r => r.lease_owner ? r.lease_owner + " until " + elapsed(r.lease_until) : "—"]],
    memory: [["Agent", "agent_id"], ["Topic", "topic"], ["Note", "content"], ["Created", r => elapsed(r.created_at)], ["Expires", r => r.expires_at ? elapsed(r.expires_at) : "—"]],
    quotas: [["Agent", "agent_id"], ["Window", "window"], ["Usage", r => r.used + " / " + r.capacity], ["Remaining", r => r.remaining === null || r.remaining === undefined ? "Unknown" : r.remaining], ["State", r => r.state || "unknown"], ["Source", "source"], ["Observed", r => elapsed(r.observed_at)], ["Reset", r => elapsed(r.reset_at)]],
    events: [["Event", "kind"], ["Entity", "entity"], ["At", r => elapsed(r.created_at)]]
  };
}
function closeEditor() { $("editor").hidden = true; $("edit-form").replaceChildren(); }
function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach(e => { e.textContent = t(e.dataset.i18n); });
  $("lang").textContent = lang === "ru" ? "EN" : "RU";
  $("heading").textContent = headings()[tab] || tab;
  if (!$("workspace").hidden) load();
}
async function load() {
  if (!token) return;
  const seq = ++generation; closeEditor(); notice(t("loading"));
  try {
    const current = tab;
    if (current === "overview") {
      const [agents, tasks, quotas, events] = await Promise.all(["agents", "tasks", "quotas", "events"].map(k => api(k + "?limit=5")));
      if (seq !== generation) return;
      $("metrics").replaceChildren(...[[t("recentAgents"), agents.length], [t("recentTasks"), tasks.length], [t("usageSnapshots"), quotas.length], [t("recentEvents"), events.length]].map(([label, n]) => { const a = element("div", undefined, "metric"); a.append(element("span", label), element("strong", n === 5 ? "5+" : n)); return a; }));
      $("section-title").textContent = t("recentActivity"); $("create").hidden = true; $("paging").hidden = true; $("search-wrap").hidden = true;
      $("content").replaceChildren(events.length ? listTable(tables().events, events) : element("p", "No activity yet. Add an agent to begin.", "empty"));
    } else {
      const q = current === "memory" ? (($("search").value || "").trim()) : "";
      const suffix = q ? "&q=" + encodeURIComponent(q) : "";
      const data = await api(current + "?limit=" + (size + 1) + "&offset=" + offset + suffix);
      if (seq !== generation) return;
      rows = data.slice(0, size);
      $("metrics").replaceChildren(); $("section-title").textContent = headings()[current];
      $("create").hidden = current === "events"; $("paging").hidden = false; $("search-wrap").hidden = current !== "memory"; $("prev").disabled = offset === 0; $("next").disabled = data.length <= size; $("page").textContent = "Page " + (offset / size + 1);
      const action = ["tasks", "agents", "memory"].includes(current) ? (td, r) => {
        if (current === "memory") td.append(button(t("delete"), async () => { if (!confirm("Delete this note?")) return; try { await api("memory/" + r.id, "DELETE"); await load(); } catch (e) { notice(e.message); } }));
        else { td.append(button(t("edit"), () => edit(r))); if (current === "tasks" && !r.cancel_requested && r.status !== "done") td.append(button(t("cancel"), async () => { try { await api("tasks/" + r.id + "/cancel", "POST", { expected_version: r.version, reason: "Cancelled from UI" }); await load(); } catch (e) { notice(e.message); } })); }
      } : null;
      $("content").replaceChildren(rows.length ? listTable(tables()[current], rows, action) : element("p", current === "quotas" ? t("emptyQuota") : t("empty"), "empty"));
    }
    notice("");
  } catch (e) { if (seq === generation) notice(e.message); }
}
function edit(r = {}) {
  const current = tab, form = $("edit-form"); form.replaceChildren(); $("editor").hidden = false;
  function field(name, label, value = "", options = null, type = "text", required = true) {
    const wrapper = element("label", label); const input = element(options ? "select" : type === "textarea" ? "textarea" : "input"); input.name = name; input.required = required;
    if (options) { for (const v of options) { const o = element("option", v); o.value = v; input.append(o); } } else if (type !== "textarea") input.type = type;
    input.value = value ?? ""; wrapper.append(input); form.append(wrapper); return input;
  }
  if (current === "agents") { const id = field("id", "Agent ID", r.id); id.readOnly = !!r.id; field("name", "Display name", r.name); field("status", "Reported status", r.status || "idle", ["idle", "working", "blocked", "offline"]); }
  if (current === "tasks") { field("title", "Title", r.title); field("description", "Description", r.description, null, "textarea", false); field("agent_id", "Agent ID (optional)", r.agent_id, null, "text", false); if (r.id) { field("status", "Status", r.status, ["pending", "running", "blocked", "done", "deferred"]); field("progress", "Progress %", r.progress, null, "number"); } }
  if (current === "memory") { field("agent_id", "Agent ID"); field("topic", "Topic"); field("content", "Note", "", null, "textarea"); }
  if (current === "quotas") { field("agent_id", "Agent ID"); field("window", "Window", "5h", ["5h", "daily", "weekly", "monthly", "custom"]); field("used", "Used units", "0", null, "number"); field("capacity", "Total units", "100", null, "number"); field("source", "Source (e.g. manual dashboard reading)"); field("observed_at", "Observation timestamp (ISO 8601)", new Date().toISOString()); field("reset_at", "Reset timestamp (ISO 8601, optional)", "", null, "text", false); }
  const submit = element("button", t("save"), "primary"); submit.type = "submit"; form.append(submit, button(t("cancel"), closeEditor));
  form.onsubmit = async e => {
    e.preventDefault(); submit.disabled = true; const data = Object.fromEntries(new FormData(form));
    if (current === "tasks") { data.agent_id = data.agent_id || null; if (r.id) { data.expected_version = r.version; data.progress = Number(data.progress); } }
    if (current === "quotas") { data.used = Number(data.used); data.capacity = Number(data.capacity); data.reset_at = data.reset_at || null; }
    try { await api(current === "tasks" && r.id ? "tasks/" + r.id : current, current === "tasks" && r.id ? "PATCH" : "POST", data); if (tab === current) await load(); }
    catch (err) { notice(err.message); submit.disabled = false; }
  };
}
$("login").addEventListener("submit", async e => { e.preventDefault(); token = new FormData(e.target).get("token"); try { await api("agents?limit=1"); e.target.reset(); $("connect").hidden = true; $("workspace").hidden = false; await load(); } catch (err) { token = ""; notice(err.message); } });
$("disconnect").onclick = () => { token = ""; generation++; rows = []; $("workspace").hidden = true; $("metrics").replaceChildren(); $("content").replaceChildren(); closeEditor(); $("connect").hidden = false; notice("Disconnected"); };
$("refresh").onclick = load; $("create").onclick = () => edit(); $("prev").onclick = () => { offset = Math.max(0, offset - size); load(); }; $("next").onclick = () => { offset += size; load(); };
$("lang").onclick = () => { lang = lang === "en" ? "ru" : "en"; applyLang(); };
$("search").addEventListener("input", () => { offset = 0; load(); });
document.querySelectorAll("[data-tab]").forEach(b => b.onclick = () => { document.querySelectorAll("[data-tab]").forEach(x => x.classList.toggle("active", x === b)); tab = b.dataset.tab; offset = 0; $("heading").textContent = headings()[tab]; load(); });
