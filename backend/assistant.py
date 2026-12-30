"""Dot / Grokbot-inspired intelligent daily assistant (local Spanish NLP + optional LLM)."""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from backend.config import HubConfig
from backend.db import HubDB


def _greeting() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Buenos días"
    if hour < 19:
        return "Buenas tardes"
    return "Buenas noches"


def build_briefing(snapshot: Dict[str, Any], config: HubConfig) -> Dict[str, Any]:
    omv = snapshot.get("omv", {})
    mail = snapshot.get("mail", {})
    todos = snapshot.get("todos", [])
    reminders = snapshot.get("reminders", [])
    gestores = snapshot.get("gestores", [])

    pending_todos = [t for t in todos if not t.get("done")]
    active_reminders = [r for r in reminders if not r.get("done")]
    active_gestores = [g for g in gestores if g.get("status") == "en_curso"]
    alert_gestores = [g for g in gestores if g.get("status") == "alerta"]

    cpu = omv.get("cpuPercent", 0)
    ram = omv.get("ramPercent", 0)
    disk = omv.get("diskPercent", 0)
    unread = mail.get("unreadCount", 0)

    alerts: List[str] = []
    if cpu >= 85:
        alerts.append(f"CPU alta en OMV ({cpu}%)")
    if ram >= 85:
        alerts.append(f"RAM alta en OMV ({ram}%)")
    if disk >= 85:
        alerts.append(f"Disco principal casi lleno ({disk}%)")
    if not omv.get("tailscale", {}).get("connected"):
        alerts.append("Tailscale desconectado en el servidor OMV")
    for g in alert_gestores:
        alerts.append(f"Gestor en alerta: {g['name']}")

    highlights: List[str] = [
        f"OMV: CPU {cpu}%, RAM {ram}%, Disco {disk}% ({omv.get('servicesActive', 0)} servicios activos).",
        f"Pendientes: {len(pending_todos)} abiertos · Recordatorios activos: {len(active_reminders)}.",
        f"Gestores en curso: {len(active_gestores)} de {len(gestores)} monitoreados.",
    ]
    if mail.get("configured"):
        highlights.append(f"Correo: {unread} mensajes sin leer.")
    else:
        highlights.append("Correo IMAP aún no configurado (ajusta .env para activarlo).")

    status_word = "con alertas" if alerts else "estable"
    headline = (
        f"OMV {status_word} (CPU {cpu}%), {unread} correos sin leer, "
        f"{len(pending_todos)} pendientes y {len(active_gestores)} gestores en curso."
    )

    return {
        "greeting": _greeting(),
        "headline": headline,
        "highlights": highlights,
        "alerts": alerts,
        "engine": "llm" if config.llm_api_key else "local",
    }


def _call_llm(message: str, snapshot: Dict[str, Any], config: HubConfig) -> str | None:
    if not config.llm_api_key:
        return None
    url = f"{config.llm_base_url}/chat/completions"
    system_prompt = (
        "Eres el asistente inteligente de OMV-HUB (estilo Dot/Grokbot) en español. "
        "Sé conciso, proactivo y útil. Usa los datos en vivo del hub para responder:\n"
        + json.dumps(
            {
                "omv": snapshot.get("omv"),
                "mail": {"unreadCount": snapshot.get("mail", {}).get("unreadCount"), "items": snapshot.get("mail", {}).get("items", [])[:5]},
                "todos": snapshot.get("todos", [])[:10],
                "reminders": snapshot.get("reminders", [])[:10],
                "gestores": snapshot.get("gestores", []),
            },
            ensure_ascii=False,
        )
    )
    payload = json.dumps(
        {
            "model": config.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message},
            ],
            "temperature": 0.3,
            "max_tokens": 350,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.llm_api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def handle_chat(
    message: str, db: HubDB, snapshot: Dict[str, Any], config: HubConfig
) -> Dict[str, Any]:
    text = (message or "").strip()
    low = text.lower()
    actions: List[str] = []
    hub_updated = False
    db.log_chat("user", text)

    # 1. Add Todo
    m_todo = re.match(
        r"^(?:agrega|añade|crear?|nuevo)\s+(?:pendiente|tarea|todo)\s*[:\-]?\s*(.+)$",
        text,
        re.IGNORECASE,
    )
    if m_todo:
        item_text = m_todo.group(1).strip()
        todo = db.create_todo(item_text, priority="normal", category="asistente")
        actions.append(f"Pendiente #{todo['id']} creado: {todo['text']}")
        hub_updated = True
        reply = f"Listo, agregué a tus pendientes: «{todo['text']}»."
        db.log_chat("assistant", reply)
        return {"reply": reply, "actionsTaken": actions, "engine": "local", "hubUpdated": hub_updated}

    # 2. Add Reminder
    m_rem = re.match(
        r"^(?:recuérdame|recuerdame|agrega recordatorio|recordatorio)\s*[:\-]?\s*(.+)$",
        text,
        re.IGNORECASE,
    )
    if m_rem:
        rem_text = m_rem.group(1).strip()
        due = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(timespec="seconds")
        rem = db.create_reminder(rem_text, due)
        actions.append(f"Recordatorio #{rem['id']} creado: {rem['title']}")
        hub_updated = True
        reply = f"Recordatorio agendado: «{rem['title']}» (programado en 1 hora; puedes ajustar la fecha en el panel)."
        db.log_chat("assistant", reply)
        return {"reply": reply, "actionsTaken": actions, "engine": "local", "hubUpdated": hub_updated}

    # 3. Update Gestor progress
    m_gest = re.search(r"gestor\s+#?(\d+).+?(\d{1,3})\s*%", low)
    if m_gest:
        gid = int(m_gest.group(1))
        pct = max(0, min(100, int(m_gest.group(2))))
        updated = db.update_gestor(gid, {"progress": pct})
        if updated:
            actions.append(f"Gestor #{gid} actualizado a {pct}%")
            hub_updated = True
            reply = f"Actualicé el gestor «{updated['name']}» al {updated['progress']}% ({updated['status']})."
            db.log_chat("assistant", reply)
            return {"reply": reply, "actionsTaken": actions, "engine": "local", "hubUpdated": hub_updated}

    # 4. Try LLM if configured
    if config.llm_api_key:
        llm_reply = _call_llm(text, snapshot, config)
        if llm_reply:
            db.log_chat("assistant", llm_reply)
            return {"reply": llm_reply, "actionsTaken": actions, "engine": "llm", "hubUpdated": False}

    # 5. Local intelligent responses
    omv = snapshot.get("omv", {})
    mail = snapshot.get("mail", {})
    gestores = snapshot.get("gestores", [])
    todos = [t for t in snapshot.get("todos", []) if not t.get("done")]

    if any(k in low for k in ("omv", "servidor", "cpu", "ram", "disco", "tailscale")):
        ts = omv.get("tailscale", {})
        reply = (
            f"Servidor {omv.get('hostname', 'OMV')}: CPU {omv.get('cpuPercent')}%, "
            f"RAM {omv.get('ramPercent')}% ({omv.get('ramUsedGb')}/{omv.get('ramTotalGb')} GB), "
            f"Disco {omv.get('diskPercent')}%, Temp {omv.get('tempC') or 'N/D'}°C, "
            f"Uptime {omv.get('uptime')}. Tailscale: {'conectado' if ts.get('connected') else 'desconectado'}."
        )
    elif any(k in low for k in ("correo", "mail", "email", "bandeja")):
        items = mail.get("items", [])[:3]
        if not mail.get("configured"):
            reply = "El correo IMAP aún no está configurado. Agrega IMAP_HOST, IMAP_USER e IMAP_PASS en tu archivo .env."
        elif not items:
            reply = "No tienes correos recientes pendientes."
        else:
            lines = [f"• {i['from']}: {i['subject']}" for i in items]
            reply = f"Tienes {mail.get('unreadCount', 0)} correos sin leer. Los más recientes:\n" + "\n".join(lines)
    elif any(k in low for k in ("gestor", "proceso", "backup", "agente")):
        if not gestores:
            reply = "No hay gestores registrados todavía."
        else:
            lines = [f"• #{g['id']} {g['name']}: {g['progress']}% ({g['status']})" for g in gestores]
            reply = "Estado actual de tus gestores:\n" + "\n".join(lines)
    elif any(k in low for k in ("pendiente", "tarea", "todo")):
        if not todos:
            reply = "¡Excelente! No tienes pendientes abiertos."
        else:
            lines = [f"• {t['text']}" for t in todos[:5]]
            reply = f"Tienes {len(todos)} pendientes abiertos:\n" + "\n".join(lines)
    else:
        brief = build_briefing(snapshot, config)
        reply = f"{brief['greeting']}. {brief['headline']}\n" + "\n".join(f"• {h}" for h in brief["highlights"])

    db.log_chat("assistant", reply)
    return {"reply": reply, "actionsTaken": actions, "engine": "local", "hubUpdated": hub_updated}
