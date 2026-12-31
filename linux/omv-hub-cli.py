#!/usr/bin/env python3
"""OMV-HUB CLI for Ubuntu Linux (zero third-party dependencies)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

CONFIG_PATH = Path.home() / ".config" / "omv-hub" / "config.json"


def load_config(args: argparse.Namespace) -> Tuple[str, str]:
    saved: Dict[str, str] = {}
    if CONFIG_PATH.is_file():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            saved = {}
    url = args.url or os.environ.get("OMV_HUB_URL") or saved.get("url") or "http://100.102.68.26:8088"
    token = args.token if args.token is not None else (os.environ.get("OMV_HUB_TOKEN") or saved.get("token") or "")
    return url.rstrip("/"), token


def api_request(url: str, token: str, path: str, method: str = "GET", body: Any = None) -> Any:
    headers: Dict[str, str] = {}
    if token:
        headers["X-Hub-Token"] = token
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        print(f"Error HTTP {err.code}: {err.read().decode('utf-8', errors='replace')}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"Error conectando a {url}{path}: {exc}", file=sys.stderr)
        sys.exit(1)


def print_status(data: Dict[str, Any]) -> None:
    omv = data.get("omv", {})
    ts = omv.get("tailscale", {})
    print(f"=== OMV Hub · {omv.get('hostname', 'omv-server')} ===")
    print(
        f"CPU: {omv.get('cpuPercent')}%  |  RAM: {omv.get('ramPercent')}% "
        f"({omv.get('ramUsedGb')}/{omv.get('ramTotalGb')} GB)  |  Disco: {omv.get('diskPercent')}%"
    )
    print(
        f"Temp: {omv.get('tempC') or 'N/D'}°C  |  Uptime: {omv.get('uptime')}  |  "
        f"Tailscale: {'OK' if ts.get('connected') else 'OFF'} ({ts.get('ip', '')})"
    )
    print("Servicios:")
    for s in omv.get("services", []):
        icon = "●" if s.get("status") == "online" else "○"
        print(f"  {icon} {s.get('name')}: {s.get('detail', s.get('status'))}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="omv-hub", description="CLI multiplataforma para OMV-HUB")
    parser.add_argument("--url", help="URL base del servidor OMV-HUB")
    parser.add_argument("--token", help="Token X-Hub-Token")
    parser.add_argument("--json", action="store_true", help="Salida JSON sin formato")

    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cfg = sub.add_parser("config", help="Guardar URL y token en ~/.config/omv-hub/config.json")
    p_cfg.add_argument("--set-url", required=True)
    p_cfg.add_argument("--set-token", default="")

    sub.add_parser("status", help="Estado del servidor OMV")
    sub.add_parser("brief", help="Resumen diario inteligente (Dot/Grokbot)")

    p_mail = sub.add_parser("mail", help="Ver correos recientes")
    p_mail.add_argument("--refresh", action="store_true")

    p_todos = sub.add_parser("todos", help="Gestionar pendientes")
    t_sub = p_todos.add_subparsers(dest="action", required=True)
    t_sub.add_parser("list")
    t_add = t_sub.add_parser("add")
    t_add.add_argument("text")
    t_add.add_argument("--priority", default="normal", choices=["low", "normal", "high"])
    t_done = t_sub.add_parser("done")
    t_done.add_argument("id", type=int)
    t_rm = t_sub.add_parser("rm")
    t_rm.add_argument("id", type=int)

    p_rem = sub.add_parser("reminders", help="Gestionar recordatorios")
    r_sub = p_rem.add_subparsers(dest="action", required=True)
    r_sub.add_parser("list")
    r_add = r_sub.add_parser("add")
    r_add.add_argument("title")
    r_add.add_argument("--due", required=True)
    r_done = r_sub.add_parser("done")
    r_done.add_argument("id", type=int)

    p_gest = sub.add_parser("gestores", help="Gestionar procesos y agentes")
    g_sub = p_gest.add_subparsers(dest="action", required=True)
    g_sub.add_parser("list")
    g_add = g_sub.add_parser("add")
    g_add.add_argument("name")
    g_add.add_argument("--owner", default="manual")
    g_add.add_argument("--detail", default="")
    g_upd = g_sub.add_parser("update")
    g_upd.add_argument("id", type=int)
    g_upd.add_argument("--progress", type=int)
    g_upd.add_argument("--status", choices=["en_curso", "pausado", "completado", "alerta"])
    g_upd.add_argument("--detail")

    p_ask = sub.add_parser("ask", help="Hablar con el asistente Dot/Grokbot")
    p_ask.add_argument("message", nargs="+")

    p_watch = sub.add_parser("watch", help="Panel en vivo en terminal")
    p_watch.add_argument("--interval", type=int, default=10)
    sub.add_parser("widget", help="Abrir el widget flotante GTK3 en el escritorio")

    args = parser.parse_args()

    if args.cmd == "widget":
        import subprocess
        widget_script = Path(__file__).resolve().parent / "omv-hub-widget.py"
        subprocess.Popen([sys.executable, str(widget_script)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        print("Widget flotante OMV Hub iniciado.")
        return

    if args.cmd == "config":
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(
            json.dumps({"url": args.set_url.rstrip("/"), "token": args.set_token}, indent=2),
            encoding="utf-8",
        )
        print(f"Configuración guardada en {CONFIG_PATH}")
        return

    url, token = load_config(args)

    if args.cmd == "status":
        data = api_request(url, token, "/api/hub")
        if args.json:
            print(json.dumps(data["omv"], ensure_ascii=False, indent=2))
        else:
            print_status(data)
    elif args.cmd == "brief":
        data = api_request(url, token, "/api/hub")
        b = data.get("briefing", {})
        if args.json:
            print(json.dumps(b, ensure_ascii=False, indent=2))
        else:
            print(f"{b.get('greeting', 'Hola')} · [{b.get('engine', 'local').upper()}]")
            print(b.get("headline", ""))
            for h in b.get("highlights", []):
                print(f"  • {h}")
            for a in b.get("alerts", []):
                print(f"  ⚠ {a}")
    elif args.cmd == "mail":
        data = api_request(url, token, "/api/mail/refresh" if args.refresh else "/api/mail", "POST" if args.refresh else "GET")
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            print(f"Correos ({data.get('unreadCount', 0)} sin leer):")
            for m in data.get("items", []):
                mark = "●" if m.get("unread") else " "
                print(f"  {mark} [{m.get('from')}] {m.get('subject')}")
    elif args.cmd == "todos":
        if args.action == "list":
            items = api_request(url, token, "/api/todos")
            if args.json:
                print(json.dumps(items, ensure_ascii=False, indent=2))
            else:
                for t in items:
                    chk = "✓" if t.get("done") else "☐"
                    print(f"  #{t['id']} {chk} [{t.get('priority')}] {t.get('text')}")
        elif args.action == "add":
            item = api_request(url, token, "/api/todos", "POST", {"text": args.text, "priority": args.priority})
            print(f"Pendiente #{item['id']} creado: {item['text']}")
        elif args.action == "done":
            item = api_request(url, token, f"/api/todos/{args.id}", "PATCH", {"done": True})
            print(f"Pendiente #{item['id']} completado.")
        elif args.action == "rm":
            api_request(url, token, f"/api/todos/{args.id}", "DELETE")
            print(f"Pendiente #{args.id} eliminado.")
    elif args.cmd == "reminders":
        if args.action == "list":
            items = api_request(url, token, "/api/reminders")
            for r in items:
                chk = "✓" if r.get("done") else "⏰"
                print(f"  #{r['id']} {chk} {r.get('title')} ({r.get('dueAt')})")
        elif args.action == "add":
            item = api_request(url, token, "/api/reminders", "POST", {"title": args.title, "dueAt": args.due})
            print(f"Recordatorio #{item['id']} creado.")
        elif args.action == "done":
            api_request(url, token, f"/api/reminders/{args.id}", "PATCH", {"done": True})
            print(f"Recordatorio #{args.id} completado.")
    elif args.cmd == "gestores":
        if args.action == "list":
            items = api_request(url, token, "/api/gestores")
            if args.json:
                print(json.dumps(items, ensure_ascii=False, indent=2))
            else:
                for g in items:
                    print(f"  #{g['id']} [{g['status']}] {g['name']} — {g['progress']}% ({g['owner']}) {g['detail']}")
        elif args.action == "add":
            item = api_request(url, token, "/api/gestores", "POST", {"name": args.name, "owner": args.owner, "detail": args.detail})
            print(f"Gestor #{item['id']} creado: {item['name']}")
        elif args.action == "update":
            payload: Dict[str, Any] = {}
            if args.progress is not None:
                payload["progress"] = args.progress
            if args.status:
                payload["status"] = args.status
            if args.detail is not None:
                payload["detail"] = args.detail
            item = api_request(url, token, f"/api/gestores/{args.id}", "PATCH", payload)
            print(f"Gestor #{item['id']} actualizado: {item['progress']}% ({item['status']})")
    elif args.cmd == "ask":
        msg = " ".join(args.message)
        res = api_request(url, token, "/api/assistant/chat", "POST", {"message": msg})
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(res.get("reply", ""))
    elif args.cmd == "watch":
        try:
            while True:
                os.system("clear")
                data = api_request(url, token, "/api/hub")
                print_status(data)
                print("\nResumen:", data.get("briefing", {}).get("headline", ""))
                print("\nGestores:")
                for g in data.get("gestores", []):
                    print(f"  • {g['name']}: {g['progress']}% ({g['status']})")
                time.sleep(max(3, args.interval))
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
