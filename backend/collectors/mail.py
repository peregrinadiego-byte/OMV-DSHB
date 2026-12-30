"""IMAP email collector with 60s TTL cache and demo mode (stdlib only)."""

from __future__ import annotations

import email
import imaplib
import threading
import time
from datetime import datetime, timedelta, timezone
from email.header import decode_header
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List

from backend.config import HubConfig

_CACHE_LOCK = threading.Lock()
_CACHE_DATA: Dict[str, Any] | None = None
_CACHE_TS: float = 0.0
_CACHE_TTL: float = 60.0


def clear_cache() -> None:
    global _CACHE_DATA, _CACHE_TS
    with _CACHE_LOCK:
        _CACHE_DATA = None
        _CACHE_TS = 0.0


def _decode_mime(raw: str | None) -> str:
    if not raw:
        return ""
    parts = decode_header(raw)
    decoded = []
    for chunk, charset in parts:
        if isinstance(chunk, bytes):
            decoded.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(str(chunk))
    return "".join(decoded).strip()


def _extract_snippet(msg: email.message.Message, max_len: int = 140) -> str:
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and not part.get_filename():
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    body = payload.decode(charset, errors="replace")
                    break
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            body = payload.decode(charset, errors="replace")
    clean = " ".join(body.split())
    return clean[:max_len] + ("…" if len(clean) > max_len else "")


def _demo_mail() -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    return {
        "configured": True,
        "unreadCount": 3,
        "items": [
            {
                "id": "demo-1",
                "from": "OpenMediaVault Alertas",
                "subject": "SMART Report: /dev/sda saludable (38°C)",
                "date": (now - timedelta(minutes=24)).isoformat(timespec="seconds"),
                "snippet": "Todos los discos pasaron la prueba rápida sin sectores reasignados.",
                "unread": True,
                "priority": "high",
            },
            {
                "id": "demo-2",
                "from": "GitHub",
                "subject": "[OMV-DSHB] Despliegue en GitHub Pages completado",
                "date": (now - timedelta(hours=2)).isoformat(timespec="seconds"),
                "snippet": "El workflow Deploy static content to Pages finalizó correctamente.",
                "unread": True,
                "priority": "normal",
            },
            {
                "id": "demo-3",
                "from": "Facturación Cloud",
                "subject": "Resumen mensual disponible",
                "date": (now - timedelta(hours=5)).isoformat(timespec="seconds"),
                "snippet": "Tu estado de cuenta del mes está listo para revisión.",
                "unread": True,
                "priority": "normal",
            },
        ],
    }


def collect_mail(config: HubConfig, force: bool = False) -> Dict[str, Any]:
    global _CACHE_DATA, _CACHE_TS
    if config.demo_mode and not (config.imap_host and config.imap_user and config.imap_pass):
        return _demo_mail()

    if not (config.imap_host and config.imap_user and config.imap_pass):
        return {"configured": False, "unreadCount": 0, "items": []}

    with _CACHE_LOCK:
        if not force and _CACHE_DATA is not None and (time.time() - _CACHE_TS) < _CACHE_TTL:
            return _CACHE_DATA

    items: List[Dict[str, Any]] = []
    unread_count = 0
    try:
        with imaplib.IMAP4_SSL(config.imap_host, config.imap_port, timeout=8) as imap:
            imap.login(config.imap_user, config.imap_pass)
            imap.select(config.imap_folder, readonly=True)

            _, unseen_data = imap.search(None, "UNSEEN")
            unseen_ids = set(unseen_data[0].split()) if unseen_data and unseen_data[0] else set()
            unread_count = len(unseen_ids)

            _, all_data = imap.search(None, "ALL")
            all_ids = all_data[0].split() if all_data and all_data[0] else []
            recent_ids = list(reversed(all_ids[-config.imap_limit :]))

            for msg_id in recent_ids:
                _, fetched = imap.fetch(msg_id, "(RFC822.HEADER BODY.PEEK[TEXT]<0.512>)")
                raw_bytes = b""
                for part in fetched:
                    if isinstance(part, tuple):
                        raw_bytes += part[1]
                msg = email.message_from_bytes(raw_bytes)
                subject = _decode_mime(msg.get("Subject")) or "(Sin asunto)"
                sender = _decode_mime(msg.get("From")) or "Desconocido"
                date_hdr = msg.get("Date")
                try:
                    dt = parsedate_to_datetime(date_hdr) if date_hdr else datetime.now(timezone.utc)
                    date_iso = dt.astimezone(timezone.utc).isoformat(timespec="seconds")
                except Exception:
                    date_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
                is_unread = msg_id in unseen_ids
                prio = "high" if any(k in subject.lower() for k in ("urgente", "alerta", "error", "smart", "crítico")) else "normal"
                items.append(
                    {
                        "id": msg_id.decode("ascii", errors="ignore"),
                        "from": sender,
                        "subject": subject,
                        "date": date_iso,
                        "snippet": _extract_snippet(msg),
                        "unread": is_unread,
                        "priority": prio,
                    }
                )
        result = {"configured": True, "unreadCount": unread_count, "items": items}
    except Exception as exc:
        result = {
            "configured": True,
            "unreadCount": 0,
            "items": [
                {
                    "id": "imap-error",
                    "from": "OMV-HUB Mail",
                    "subject": "Error de conexión IMAP",
                    "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "snippet": str(exc)[:140],
                    "unread": True,
                    "priority": "high",
                }
            ],
        }

    with _CACHE_LOCK:
        _CACHE_DATA = result
        _CACHE_TS = time.time()
    return result
