"""OMV-HUB HTTP API & Static Frontend Server (Python 3 stdlib only)."""

from __future__ import annotations

import json
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Tuple
from urllib.parse import urlparse

from backend.assistant import build_briefing, handle_chat
from backend.collectors.gestores import collect_gestores
from backend.collectors.mail import clear_cache as clear_mail_cache
from backend.collectors.mail import collect_mail
from backend.collectors.omv import collect_omv, to_legacy_status
from backend.config import HubConfig
from backend.db import HubDB, utc_now_iso

VERSION = "2.0.0"


class HubApp:
    def __init__(self, config: HubConfig) -> None:
        self.config = config
        self.db = HubDB(config.db_path, demo=config.demo_mode)

    def build_snapshot(self, force_mail: bool = False) -> Dict[str, Any]:
        omv = collect_omv(self.config)
        mail = collect_mail(self.config, force=force_mail)
        todos = self.db.list_todos()
        reminders = self.db.list_reminders()
        gestores = collect_gestores(self.db)
        snapshot: Dict[str, Any] = {
            "generatedAt": utc_now_iso(),
            "demo": self.config.demo_mode,
            "omv": omv,
            "mail": mail,
            "todos": todos,
            "reminders": reminders,
            "gestores": gestores,
        }
        snapshot["briefing"] = build_briefing(snapshot, self.config)
        return snapshot


def _make_handler(app: HubApp):
    static_root = Path(app.config.static_dir).resolve()

    class HubHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _cors_headers(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Hub-Token, Authorization")

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(min(length, 1_048_576))
            try:
                data = json.loads(raw.decode("utf-8"))
                return data if isinstance(data, dict) else {}
            except json.JSONDecodeError:
                return {}

        def _check_auth(self) -> bool:
            token = app.config.api_token
            if not token:
                return True
            hdr = self.headers.get("X-Hub-Token", "")
            auth = self.headers.get("Authorization", "")
            if hdr == token or auth == f"Bearer {token}":
                return True
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            return False

        def _serve_static(self, path: str) -> None:
            rel = "index.html" if path in ("/", "") else path.lstrip("/")
            if rel.startswith(("backend/", "data/", "tests/", ".git/", ".env")):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            target = (static_root / rel).resolve()
            if not str(target).startswith(str(static_root)) or not target.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            ctype, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self._cors_headers()
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self._cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "service": "omv-hub",
                        "version": VERSION,
                        "demo": app.config.demo_mode,
                        "time": utc_now_iso(),
                    },
                )
                return

            if path == "/status.json":
                if not self._check_auth():
                    return
                omv = collect_omv(app.config)
                self._send_json(HTTPStatus.OK, to_legacy_status(omv))
                return

            if path.startswith("/api/"):
                if not self._check_auth():
                    return
                if path == "/api/hub":
                    self._send_json(HTTPStatus.OK, app.build_snapshot())
                    return
                if path == "/api/todos":
                    self._send_json(HTTPStatus.OK, app.db.list_todos())
                    return
                if path == "/api/reminders":
                    self._send_json(HTTPStatus.OK, app.db.list_reminders())
                    return
                if path == "/api/gestores":
                    self._send_json(HTTPStatus.OK, collect_gestores(app.db))
                    return
                if path == "/api/mail":
                    self._send_json(HTTPStatus.OK, collect_mail(app.config))
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
                return

            self._serve_static(path)

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if not self._check_auth():
                return
            body = self._read_json()

            if path == "/api/todos":
                text = str(body.get("text", "")).strip()
                if not text:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "text is required"})
                    return
                item = app.db.create_todo(
                    text,
                    priority=str(body.get("priority", "normal")),
                    category=str(body.get("category", "general")),
                )
                self._send_json(HTTPStatus.CREATED, item)
                return

            if path == "/api/reminders":
                title = str(body.get("title", "")).strip()
                if not title:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "title is required"})
                    return
                item = app.db.create_reminder(title, str(body.get("dueAt", utc_now_iso())))
                self._send_json(HTTPStatus.CREATED, item)
                return

            if path == "/api/gestores":
                name = str(body.get("name", "")).strip()
                if not name:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "name is required"})
                    return
                item = app.db.create_gestor(
                    name=name,
                    owner=str(body.get("owner", "sistema")),
                    status=str(body.get("status", "en_curso")),
                    progress=int(body.get("progress", 0)),
                    detail=str(body.get("detail", "")),
                )
                self._send_json(HTTPStatus.CREATED, item)
                return

            if path == "/api/mail/refresh":
                clear_mail_cache()
                self._send_json(HTTPStatus.OK, collect_mail(app.config, force=True))
                return

            if path == "/api/assistant/chat":
                msg = str(body.get("message", "")).strip()
                if not msg:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "message is required"})
                    return
                snapshot = app.build_snapshot()
                result = handle_chat(msg, app.db, snapshot, app.config)
                self._send_json(HTTPStatus.OK, result)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})

        def do_PATCH(self) -> None:
            path = urlparse(self.path).path
            if not self._check_auth():
                return
            body = self._read_json()

            m = re.match(r"^/api/(todos|reminders|gestores)/(\d+)$", path)
            if not m:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
                return
            resource, item_id = m.group(1), int(m.group(2))
            if resource == "todos":
                updated = app.db.update_todo(item_id, body)
            elif resource == "reminders":
                updated = app.db.update_reminder(item_id, body)
            else:
                updated = app.db.update_gestor(item_id, body)

            if updated is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Item not found"})
                return
            self._send_json(HTTPStatus.OK, updated)

        def do_DELETE(self) -> None:
            path = urlparse(self.path).path
            if not self._check_auth():
                return
            m = re.match(r"^/api/(todos|reminders|gestores)/(\d+)$", path)
            if not m:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
                return
            resource, item_id = m.group(1), int(m.group(2))
            if resource == "todos":
                ok = app.db.delete_todo(item_id)
            elif resource == "reminders":
                ok = app.db.delete_reminder(item_id)
            else:
                ok = app.db.delete_gestor(item_id)
            if not ok:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Item not found"})
                return
            self._send_json(HTTPStatus.OK, {"deleted": True, "id": item_id})

    return HubHandler


def create_server(config: HubConfig | None = None) -> Tuple[ThreadingHTTPServer, HubApp]:
    cfg = config or HubConfig.load()
    app = HubApp(cfg)
    server = ThreadingHTTPServer((cfg.host, cfg.port), _make_handler(app))
    return server, app


def main() -> None:
    cfg = HubConfig.load()
    server, _ = create_server(cfg)
    print(f"OMV-HUB v{VERSION} escuchando en http://{cfg.host}:{cfg.port} (demo={cfg.demo_mode})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
