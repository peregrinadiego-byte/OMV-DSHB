// Variables used by Scriptable.
// icon-color: deep-blue; icon-glyph: server;
// OMV-HUB Home Screen Widget (Small / Medium / Large)

(async () => {
  const DEFAULT_URL = "http://100.102.68.26:8088";
  const DEFAULT_TOKEN = "";

  function loadConfig() {
    let url = DEFAULT_URL;
    let token = DEFAULT_TOKEN;
    try {
      if (Keychain.contains("OMV_HUB_URL")) url = Keychain.get("OMV_HUB_URL");
      if (Keychain.contains("OMV_HUB_TOKEN")) token = Keychain.get("OMV_HUB_TOKEN");
    } catch (_) {}
    if (args.widgetParameter) {
      const parts = String(args.widgetParameter).split("|");
      if (parts[0]) url = parts[0].trim();
      if (parts[1]) token = parts[1].trim();
    }
    return { url: url.replace(/\/+$/, ""), token };
  }

  async function fetchHub(cfg) {
    const req = new Request(`${cfg.url}/api/hub`);
    req.timeoutInterval = 8;
    if (cfg.token) req.headers = { "X-Hub-Token": cfg.token };
    return await req.loadJSON();
  }

  function addMetric(stack, label, value, colorHex) {
    const col = stack.addStack();
    col.layoutVertically();
    col.backgroundColor = new Color("#151c27");
    col.cornerRadius = 10;
    col.setPadding(6, 8, 6, 8);
    const k = col.addText(label);
    k.font = Font.semiboldSystemFont(9);
    k.textColor = new Color("#8b949e");
    const v = col.addText(value);
    v.font = Font.boldSystemFont(13);
    v.textColor = new Color(colorHex || "#f0f6fc");
  }

  const cfg = loadConfig();
  const w = new ListWidget();
  const bg = new LinearGradient();
  bg.colors = [new Color("#0f1520"), new Color("#0b0e13")];
  bg.locations = [0, 1];
  w.backgroundGradient = bg;
  w.setPadding(12, 14, 12, 14);
  w.url = cfg.url;

  const family = config.widgetFamily || "medium";

  try {
    const data = await fetchHub(cfg);
    const omv = data.omv || {};
    const mail = data.mail || {};
    const todos = (data.todos || []).filter((t) => !t.done);
    const gestores = data.gestores || [];
    const activeGestores = gestores.filter((g) => g.status === "en_curso");
    const tsOk = Boolean(omv.tailscale && omv.tailscale.connected);

    // Header
    const head = w.addStack();
    head.centerAlignContent();
    const title = head.addText("● OMV Hub");
    title.font = Font.boldSystemFont(13);
    title.textColor = new Color("#58a6ff");
    head.addSpacer();
    const ts = head.addText(tsOk ? `TS ${omv.tailscale.pingMs || ""}ms` : "TS off");
    ts.font = Font.semiboldSystemFont(10);
    ts.textColor = new Color(tsOk ? "#3fb950" : "#f85149");

    w.addSpacer(6);

    // Metrics row
    const row = w.addStack();
    row.spacing = 6;
    addMetric(row, "CPU", `${omv.cpuPercent ?? "--"}%`, "#f0f6fc");
    addMetric(row, "RAM", `${omv.ramPercent ?? "--"}%`, "#f0f6fc");
    addMetric(row, "DISCO", `${omv.diskPercent ?? "--"}%`, "#f0f6fc");
    if (family !== "small") {
      addMetric(row, "MAIL", `${mail.unreadCount ?? 0}`, "#58a6ff");
      addMetric(row, "TAREAS", `${todos.length}`, "#3fb950");
    }

    w.addSpacer(8);

    // Briefing line
    const brief = w.addText(data.briefing?.headline || "Servidor estable.");
    brief.font = Font.mediumSystemFont(family === "small" ? 10 : 11);
    brief.textColor = new Color("#c9d1d9");
    brief.lineLimit = family === "small" ? 2 : 3;

    if (family === "large") {
      w.addSpacer(8);
      const gTitle = w.addText(`GESTORES (${activeGestores.length} en curso)`);
      gTitle.font = Font.boldSystemFont(10);
      gTitle.textColor = new Color("#8b949e");
      w.addSpacer(4);
      gestores.slice(0, 3).forEach((g) => {
        const line = w.addText(`• ${g.name} — ${g.progress}% (${g.status})`);
        line.font = Font.regularSystemFont(11);
        line.textColor = new Color("#f0f6fc");
        line.lineLimit = 1;
      });

      w.addSpacer(8);
      const tTitle = w.addText(`PENDIENTES (${todos.length})`);
      tTitle.font = Font.boldSystemFont(10);
      tTitle.textColor = new Color("#8b949e");
      w.addSpacer(4);
      todos.slice(0, 3).forEach((t) => {
        const line = w.addText(`☐ ${t.text}`);
        line.font = Font.regularSystemFont(11);
        line.textColor = new Color("#c9d1d9");
        line.lineLimit = 1;
      });
    }
  } catch (err) {
    const t = w.addText("OMV Hub · Sin conexión");
    t.font = Font.boldSystemFont(13);
    t.textColor = new Color("#f85149");
    w.addSpacer(6);
    const sub = w.addText(`Verifica Tailscale y URL:\n${cfg.url}`);
    sub.font = Font.regularSystemFont(11);
    sub.textColor = new Color("#8b949e");
  }

  if (config.runsInWidget) {
    Script.setWidget(w);
  } else {
    await w.presentMedium();
  }
  Script.complete();
})();
