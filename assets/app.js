(() => {
  "use strict";

  const CFG_KEY = "omv_hub_v2_cfg";
  const DEMO_KEY = "omv_hub_v2_demo_state";

  function defaultHubUrl() {
    if (window.location.protocol.startsWith("http") && !window.location.hostname.endsWith("github.io")) {
      return window.location.origin;
    }
    return "http://100.102.68.26:8088";
  }

  const DEFAULTS = {
    hubUrl: defaultHubUrl(),
    ombUrl: "http://100.102.68.26/",
    token: "",
    intervalSec: 30,
  };

  let isDemo = false;
  let pollTimer = null;

  function getCfg() {
    try {
      return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(CFG_KEY) || "{}") };
    } catch {
      return { ...DEFAULTS };
    }
  }

  function saveCfg(cfg) {
    localStorage.setItem(CFG_KEY, JSON.stringify(cfg));
  }

  function buildDemoSnapshot() {
    const saved = (() => {
      try { return JSON.parse(localStorage.getItem(DEMO_KEY) || "null"); } catch { return null; }
    })();
    if (saved) return saved;
    const now = new Date().toISOString();
    return {
      generatedAt: now,
      demo: true,
      briefing: {
        greeting: "Hola",
        headline: "OMV estable (CPU 14%), 3 correos sin leer, 2 pendientes y 2 gestores en curso.",
        highlights: [
          "OMV: CPU 14%, RAM 42%, Disco 61% (5 servicios activos).",
          "Pendientes: 2 abiertos · Recordatorios activos: 2.",
          "Gestores en curso: 2 de 3 monitoreados.",
        ],
        alerts: [],
        engine: "local",
      },
      omv: {
        hostname: "omv-server (demo)",
        cpuPercent: 14,
        ramPercent: 42,
        ramUsedGb: 6.7,
        ramTotalGb: 16.0,
        diskPercent: 61,
        tempC: 44,
        uptime: "12d 4h",
        load1m: 0.32,
        disks: [
          { mount: "/", usedPercent: 41, freeGb: 62.4 },
          { mount: "/srv/dev-disk-by-uuid-nas", usedPercent: 61, freeGb: 1480.0 },
        ],
        services: [
          { name: "Nextcloud", status: "online", detail: "38% usado" },
          { name: "openmediavault-engined", status: "online", detail: "active" },
          { name: "smbd", status: "online", detail: "active" },
          { name: "docker", status: "online", detail: "6 contenedores" },
        ],
        servicesActive: 4,
        tailscale: { connected: true, pingMs: 18, ip: "100.102.68.26" },
      },
      mail: {
        configured: true,
        unreadCount: 3,
        items: [
          { id: "d1", from: "OpenMediaVault Alertas", subject: "SMART Report: /dev/sda saludable", date: now, snippet: "Todos los discos sin sectores reasignados.", unread: true, priority: "high" },
          { id: "d2", from: "GitHub", subject: "[OMV-DSHB] Despliegue en Pages listo", date: now, snippet: "Workflow estático completado correctamente.", unread: true, priority: "normal" },
        ],
      },
      todos: [
        { id: 1, text: "Activar tailscale serve --bg 8088 en OMV", done: false, priority: "high", category: "servidor" },
        { id: 2, text: "Instalar widget Scriptable en iPhone 16", done: false, priority: "normal", category: "hub" },
      ],
      reminders: [
        { id: 1, title: "Backup semanal de fotos a OMV", dueAt: now, done: false, notified: false },
      ],
      gestores: [
        { id: 1, name: "Backup OMV -> NAS", owner: "rsync-agent", status: "en_curso", progress: 74, detail: "Sincronizando /srv/datos" },
        { id: 2, name: "Indexado Nextcloud", owner: "nextcloud-cron", status: "completado", progress: 100, detail: "Completado sin errores" },
        { id: 3, name: "Gestor de Correos", owner: "mail-watcher", status: "en_curso", progress: 60, detail: "Monitoreando INBOX" },
      ],
    };
  }

  function saveDemo(state) {
    localStorage.setItem(DEMO_KEY, JSON.stringify(state));
  }

  async function api(path, options = {}) {
    const cfg = getCfg();
    const base = cfg.hubUrl.replace(/\/+$/, "");
    const headers = { ...(options.headers || {}) };
    if (cfg.token) headers["X-Hub-Token"] = cfg.token;
    if (options.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    const res = await fetch(`${base}${path}`, { ...options, headers, cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  }

  function esc(str) {
    return String(str ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function setClock() {
    document.getElementById("clock").textContent = new Date().toLocaleString("es-MX", {
      weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
    });
  }

  function render(data) {
    const cfg = getCfg();
    document.getElementById("ombLink").href = cfg.ombUrl;

    // Topbar
    const ts = data.omv?.tailscale || {};
    document.getElementById("tsDot").className = "dot " + (ts.connected ? "ok" : "bad");
    document.getElementById("tsText").textContent = ts.connected ? `TS ${ts.pingMs ?? ""}ms` : "TS off";
    document.getElementById("modeBadge").textContent = isDemo || data.demo ? "MODO DEMO" : "EN VIVO";

    // OMV Telemetry
    const omv = data.omv || {};
    document.getElementById("omvHost").textContent = `${omv.hostname || "omv-server"} · ${ts.ip || "Tailscale"}`;
    document.getElementById("mCpu").textContent = `${omv.cpuPercent ?? "--"}%`;
    document.getElementById("mRam").textContent = `${omv.ramPercent ?? "--"}%`;
    document.getElementById("mDisk").textContent = `${omv.diskPercent ?? "--"}%`;
    document.getElementById("mTemp").textContent = omv.tempC != null ? `${omv.tempC}°C` : "N/D";
    document.getElementById("mUptime").textContent = omv.uptime || "--";
    document.getElementById("mLoad").textContent = omv.load1m != null ? String(omv.load1m) : "--";

    const diskList = document.getElementById("diskList");
    diskList.innerHTML = (omv.disks || []).map((d) => `
      <div class="item">
        <div class="item-col">
          <div class="item-title">${esc(d.mount)}</div>
          <div class="progress-track"><div class="progress-fill" style="width:${d.usedPercent}%"></div></div>
        </div>
        <span class="item-meta">${d.usedPercent}% · ${d.freeGb} GB libres</span>
      </div>
    `).join("");

    const svcGrid = document.getElementById("serviceGrid");
    svcGrid.innerHTML = (omv.services || []).map((s) => `
      <div class="service">
        <div class="name"><span class="dot ${s.status === "online" ? "ok" : "bad"}"></span>${esc(s.name)}</div>
        <div class="state">${esc(s.detail || s.status)}</div>
      </div>
    `).join("");

    // Briefing
    const b = data.briefing || {};
    document.getElementById("briefGreeting").textContent = b.greeting || "Hola";
    document.getElementById("briefHeadline").textContent = b.headline || "";
    document.getElementById("engineBadge").textContent = (b.engine || "local").toUpperCase();
    document.getElementById("briefHighlights").innerHTML = (b.highlights || []).map((h) => `<li>${esc(h)}</li>`).join("");
    document.getElementById("briefAlerts").innerHTML = (b.alerts || []).map((a) => `<div class="alert-pill">⚠ ${esc(a)}</div>`).join("");

    // Gestores
    const gestores = data.gestores || [];
    document.getElementById("gestoresCount").textContent = String(gestores.length);
    document.getElementById("gestoresList").innerHTML = gestores.map((g) => `
      <div class="item">
        <div class="item-col">
          <div class="row-gap">
            <span class="item-title">${esc(g.name)}</span>
            <span class="badge ${esc(g.status)}">${esc(g.status)}</span>
          </div>
          <div class="item-meta">${esc(g.owner)} · ${esc(g.detail || "Sin detalle")} (${g.progress}%)</div>
          <div class="progress-track"><div class="progress-fill" style="width:${g.progress}%"></div></div>
        </div>
        <div class="row-gap">
          <button class="btn-xs" data-g-bump="${g.id}" data-g-prog="${g.progress}">+10%</button>
          <button class="btn-xs" data-g-del="${g.id}">✕</button>
        </div>
      </div>
    `).join("") || `<div class="sub">Sin gestores registrados.</div>`;

    // Mail
    const mail = data.mail || { configured: false, unreadCount: 0, items: [] };
    document.getElementById("mailBadge").textContent = mail.configured ? `${mail.unreadCount} sin leer` : "Sin IMAP";
    document.getElementById("mailList").innerHTML = (mail.items || []).map((m) => `
      <div class="item">
        <div class="item-col">
          <div class="item-title">${m.unread ? "● " : ""}${esc(m.subject)}</div>
          <div class="item-meta">${esc(m.from)}</div>
          <div class="item-meta">${esc(m.snippet)}</div>
        </div>
      </div>
    `).join("") || `<div class="sub">${mail.configured ? "Bandeja limpia." : "Configura IMAP en .env para ver tus correos."}</div>`;

    // Todos
    const todos = data.todos || [];
    const pct = todos.length ? Math.round((todos.filter((t) => t.done).length / todos.length) * 100) : 0;
    document.getElementById("todoPct").textContent = `${pct}%`;
    document.getElementById("progressBar").style.width = `${pct}%`;
    document.getElementById("todoList").innerHTML = todos.map((t) => `
      <div class="item ${t.done ? "done" : ""}">
        <label class="item-main">
          <input type="checkbox" data-todo-toggle="${t.id}" ${t.done ? "checked" : ""} />
          <span>${esc(t.text)}</span>
        </label>
        <button class="btn-xs" data-todo-del="${t.id}">✕</button>
      </div>
    `).join("") || `<div class="sub">Sin pendientes.</div>`;

    // Reminders
    const rems = data.reminders || [];
    document.getElementById("remCount").textContent = String(rems.filter((r) => !r.done).length);
    document.getElementById("reminderList").innerHTML = rems.map((r) => `
      <div class="item ${r.done ? "done" : ""}">
        <label class="item-main">
          <input type="checkbox" data-rem-toggle="${r.id}" ${r.done ? "checked" : ""} />
          <div class="item-col">
            <span class="item-title">${esc(r.title)}</span>
            <span class="item-meta">${esc(String(r.dueAt || "").replace("T", " ").slice(0, 16))}</span>
          </div>
        </label>
        <button class="btn-xs" data-rem-del="${r.id}">✕</button>
      </div>
    `).join("") || `<div class="sub">Sin recordatorios.</div>`;
  }

  async function loadHub() {
    const cfg = getCfg();
    try {
      const data = await api("/api/hub");
      isDemo = Boolean(data.demo);
      document.getElementById("mixedBanner").classList.add("hidden");
      render(data);
    } catch {
      isDemo = true;
      if (window.location.protocol === "https:" && cfg.hubUrl.startsWith("http://")) {
        document.getElementById("mixedBanner").classList.remove("hidden");
      }
      render(buildDemoSnapshot());
    }
  }

  function appendChat(role, text) {
    const log = document.getElementById("chatLog");
    const el = document.createElement("div");
    el.className = `msg ${role}`;
    el.textContent = text;
    log.appendChild(el);
    log.scrollTop = log.scrollHeight;
  }

  async function sendChat(message) {
    if (!message.trim()) return;
    appendChat("user", message);
    if (isDemo) {
      const demo = buildDemoSnapshot();
      appendChat("bot", `[Demo] ${demo.briefing.headline}`);
      return;
    }
    try {
      const res = await api("/api/assistant/chat", { method: "POST", body: JSON.stringify({ message }) });
      appendChat("bot", res.reply || "Listo.");
      if (res.hubUpdated) await loadHub();
    } catch {
      appendChat("bot", "No pude conectar con el backend OMV-HUB.");
    }
  }

  // Event delegation for lists
  document.addEventListener("click", async (e) => {
    const t = e.target;
    if (!(t instanceof HTMLElement)) return;

    if (t.dataset.prompt) {
      sendChat(t.dataset.prompt);
      return;
    }
    if (t.dataset.todoDel) {
      const id = Number(t.dataset.todoDel);
      if (isDemo) {
        const d = buildDemoSnapshot();
        d.todos = d.todos.filter((x) => x.id !== id);
        saveDemo(d); render(d); return;
      }
      await api(`/api/todos/${id}`, { method: "DELETE" });
      await loadHub();
    } else if (t.dataset.remDel) {
      const id = Number(t.dataset.remDel);
      if (isDemo) {
        const d = buildDemoSnapshot();
        d.reminders = d.reminders.filter((x) => x.id !== id);
        saveDemo(d); render(d); return;
      }
      await api(`/api/reminders/${id}`, { method: "DELETE" });
      await loadHub();
    } else if (t.dataset.gDel) {
      const id = Number(t.dataset.gDel);
      if (isDemo) {
        const d = buildDemoSnapshot();
        d.gestores = d.gestores.filter((x) => x.id !== id);
        saveDemo(d); render(d); return;
      }
      await api(`/api/gestores/${id}`, { method: "DELETE" });
      await loadHub();
    } else if (t.dataset.gBump) {
      const id = Number(t.dataset.gBump);
      const next = Math.min(100, Number(t.dataset.gProg || 0) + 10);
      if (isDemo) {
        const d = buildDemoSnapshot();
        const g = d.gestores.find((x) => x.id === id);
        if (g) { g.progress = next; if (next === 100) g.status = "completado"; }
        saveDemo(d); render(d); return;
      }
      await api(`/api/gestores/${id}`, { method: "PATCH", body: JSON.stringify({ progress: next }) });
      await loadHub();
    }
  });

  document.addEventListener("change", async (e) => {
    const t = e.target;
    if (!(t instanceof HTMLInputElement)) return;
    if (t.dataset.todoToggle) {
      const id = Number(t.dataset.todoToggle);
      if (isDemo) {
        const d = buildDemoSnapshot();
        const item = d.todos.find((x) => x.id === id);
        if (item) item.done = t.checked;
        saveDemo(d); render(d); return;
      }
      await api(`/api/todos/${id}`, { method: "PATCH", body: JSON.stringify({ done: t.checked }) });
      await loadHub();
    } else if (t.dataset.remToggle) {
      const id = Number(t.dataset.remToggle);
      if (isDemo) {
        const d = buildDemoSnapshot();
        const item = d.reminders.find((x) => x.id === id);
        if (item) item.done = t.checked;
        saveDemo(d); render(d); return;
      }
      await api(`/api/reminders/${id}`, { method: "PATCH", body: JSON.stringify({ done: t.checked }) });
      await loadHub();
    }
  });

  document.getElementById("chatForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const input = document.getElementById("chatInput");
    const msg = input.value.trim();
    input.value = "";
    sendChat(msg);
  });

  document.getElementById("todoForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("todoInput");
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    if (isDemo) {
      const d = buildDemoSnapshot();
      d.todos.unshift({ id: Date.now(), text, done: false, priority: "normal", category: "general" });
      saveDemo(d); render(d); return;
    }
    await api("/api/todos", { method: "POST", body: JSON.stringify({ text }) });
    await loadHub();
  });

  document.getElementById("reminderForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const titleEl = document.getElementById("remTitle");
    const dueEl = document.getElementById("remDue");
    const title = titleEl.value.trim();
    if (!title) return;
    const dueAt = dueEl.value ? new Date(dueEl.value).toISOString() : new Date(Date.now() + 3600000).toISOString();
    titleEl.value = "";
    dueEl.value = "";
    if (isDemo) {
      const d = buildDemoSnapshot();
      d.reminders.unshift({ id: Date.now(), title, dueAt, done: false, notified: false });
      saveDemo(d); render(d); return;
    }
    await api("/api/reminders", { method: "POST", body: JSON.stringify({ title, dueAt }) });
    await loadHub();
  });

  document.getElementById("gestorForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const nameEl = document.getElementById("gestorName");
    const ownerEl = document.getElementById("gestorOwner");
    const name = nameEl.value.trim();
    if (!name) return;
    const owner = ownerEl.value.trim() || "manual";
    nameEl.value = "";
    ownerEl.value = "";
    if (isDemo) {
      const d = buildDemoSnapshot();
      d.gestores.push({ id: Date.now(), name, owner, status: "en_curso", progress: 10, detail: "Iniciado" });
      saveDemo(d); render(d); return;
    }
    await api("/api/gestores", { method: "POST", body: JSON.stringify({ name, owner, progress: 10 }) });
    await loadHub();
  });

  document.getElementById("refreshMailBtn").addEventListener("click", async () => {
    if (!isDemo) await api("/api/mail/refresh", { method: "POST" }).catch(() => {});
    await loadHub();
  });

  document.getElementById("refreshBtn").addEventListener("click", loadHub);
  document.getElementById("dismissBanner").addEventListener("click", () => {
    document.getElementById("mixedBanner").classList.add("hidden");
  });

  const dialog = document.getElementById("settingsDialog");
  document.getElementById("openSettings").addEventListener("click", () => {
    const cfg = getCfg();
    document.getElementById("cfgHubUrl").value = cfg.hubUrl;
    document.getElementById("cfgOmbUrl").value = cfg.ombUrl;
    document.getElementById("cfgToken").value = cfg.token;
    document.getElementById("cfgInterval").value = cfg.intervalSec;
    dialog.showModal();
  });
  document.getElementById("closeSettings").addEventListener("click", () => dialog.close());
  document.getElementById("settingsForm").addEventListener("submit", () => {
    saveCfg({
      hubUrl: document.getElementById("cfgHubUrl").value.trim() || defaultHubUrl(),
      ombUrl: document.getElementById("cfgOmbUrl").value.trim() || DEFAULTS.ombUrl,
      token: document.getElementById("cfgToken").value.trim(),
      intervalSec: Math.max(10, Number(document.getElementById("cfgInterval").value || 30)),
    });
    startPolling();
    loadHub();
  });

  function startPolling() {
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(loadHub, getCfg().intervalSec * 1000);
  }

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  }

  setClock();
  setInterval(setClock, 30000);
  startPolling();
  loadHub();
})();
