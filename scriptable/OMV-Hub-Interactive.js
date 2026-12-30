// Variables used by Scriptable.
// icon-color: purple; icon-glyph: magic;
// OMV-HUB Interactive Controller (Dot / Grokbot-style in-app menu)

(async () => {
  const DEFAULT_URL = "http://100.102.68.26:8088";

  function getCfg() {
    let url = DEFAULT_URL;
    let token = "";
    try {
      if (Keychain.contains("OMV_HUB_URL")) url = Keychain.get("OMV_HUB_URL");
      if (Keychain.contains("OMV_HUB_TOKEN")) token = Keychain.get("OMV_HUB_TOKEN");
    } catch (_) {}
    return { url: url.replace(/\/+$/, ""), token };
  }

  async function api(cfg, path, method = "GET", body = null) {
    const req = new Request(`${cfg.url}${path}`);
    req.method = method;
    req.timeoutInterval = 10;
    const headers = {};
    if (cfg.token) headers["X-Hub-Token"] = cfg.token;
    if (body) {
      headers["Content-Type"] = "application/json";
      req.body = JSON.stringify(body);
    }
    req.headers = headers;
    return await req.loadJSON();
  }

  async function promptText(title, placeholder, initial = "") {
    const a = new Alert();
    a.title = title;
    a.addTextField(placeholder, initial);
    a.addAction("Aceptar");
    a.addCancelAction("Cancelar");
    const idx = await a.presentAlert();
    return idx === 0 ? a.textFieldValue(0).trim() : null;
  }

  async function showMsg(title, message) {
    const a = new Alert();
    a.title = title;
    a.message = message;
    a.addAction("OK");
    await a.presentAlert();
  }

  const cfg = getCfg();
  const menu = new Alert();
  menu.title = "OMV Hub · Asistente";
  menu.message = cfg.url;
  menu.addAction("🤖 Preguntar a Dot / Grokbot");
  menu.addAction("📊 Resumen diario y OMV");
  menu.addAction("✅ Agregar pendiente");
  menu.addAction("⏰ Agregar recordatorio");
  menu.addAction("📧 Correos recientes");
  menu.addAction("⚙️ Configurar URL / Token");
  menu.addAction("🌐 Abrir Dashboard Web");
  menu.addCancelAction("Cerrar");

  const choice = await menu.presentSheet();
  try {
    if (choice === 0) {
      const msg = await promptText("Asistente OMV Hub", "Ej: agrega pendiente revisar discos");
      if (msg) {
        const res = await api(cfg, "/api/assistant/chat", "POST", { message: msg });
        await showMsg("Respuesta", res.reply || "Listo.");
      }
    } else if (choice === 1) {
      const data = await api(cfg, "/api/hub");
      const b = data.briefing || {};
      const lines = [b.headline || "", "", ...(b.highlights || []).map((x) => `• ${x}`)];
      await showMsg(b.greeting || "Resumen OMV", lines.join("\n"));
    } else if (choice === 2) {
      const text = await promptText("Nuevo pendiente", "Descripción de la tarea");
      if (text) {
        await api(cfg, "/api/todos", "POST", { text });
        await showMsg("Pendiente guardado", text);
      }
    } else if (choice === 3) {
      const title = await promptText("Nuevo recordatorio", "Ej: Backup de fotos");
      if (title) {
        const dueAt = new Date(Date.now() + 3600000).toISOString();
        await api(cfg, "/api/reminders", "POST", { title, dueAt });
        await showMsg("Recordatorio guardado", `${title}\n(En 1 hora)`);
      }
    } else if (choice === 4) {
      const mail = await api(cfg, "/api/mail");
      const items = (mail.items || []).slice(0, 5);
      const body = items.length
        ? items.map((m) => `• ${m.from}\n  ${m.subject}`).join("\n\n")
        : "Sin correos recientes o IMAP no configurado.";
      await showMsg(`Correos (${mail.unreadCount || 0} sin leer)`, body);
    } else if (choice === 5) {
      const newUrl = await promptText("URL del Hub", "https://omv-server.ts.net", cfg.url);
      if (newUrl) Keychain.set("OMV_HUB_URL", newUrl);
      const newTok = await promptText("Token API (opcional)", "X-Hub-Token", cfg.token);
      if (newTok !== null) Keychain.set("OMV_HUB_TOKEN", newTok);
      await showMsg("Configuración guardada", "Se actualizó Keychain correctamente.");
    } else if (choice === 6) {
      Safari.open(cfg.url);
    }
  } catch (err) {
    await showMsg("Error de conexión", String(err));
  }

  Script.complete();
})();
