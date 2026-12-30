"""SQLite persistence layer for OMV-HUB (todos, reminders, gestores, chat)."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class HubDB:
    def __init__(self, db_path: str, demo: bool = False) -> None:
        self.db_path = db_path
        self._lock = threading.RLock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        if demo:
            self.seed_demo_data()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS todos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0,
                    priority TEXT NOT NULL DEFAULT 'normal',
                    category TEXT NOT NULL DEFAULT 'general',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    due_at TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0,
                    notified INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS gestores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    owner TEXT NOT NULL DEFAULT 'sistema',
                    status TEXT NOT NULL DEFAULT 'en_curso',
                    progress INTEGER NOT NULL DEFAULT 0,
                    detail TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def seed_demo_data(self) -> None:
        now = datetime.now(timezone.utc)
        with self._lock, self._connect() as conn:
            if conn.execute("SELECT COUNT(*) FROM todos").fetchone()[0] == 0:
                conn.executemany(
                    "INSERT INTO todos (text, done, priority, category, created_at) VALUES (?, ?, ?, ?, ?)",
                    [
                        ("Revisar SMART de discos en OpenMediaVault", 0, "high", "servidor", utc_now_iso()),
                        ("Responder correo de facturación mensual", 0, "normal", "correo", utc_now_iso()),
                        ("Instalar widget de Scriptable en iPhone 16", 1, "low", "hub", utc_now_iso()),
                    ],
                )
            if conn.execute("SELECT COUNT(*) FROM reminders").fetchone()[0] == 0:
                conn.executemany(
                    "INSERT INTO reminders (title, due_at, done, notified, created_at) VALUES (?, ?, ?, ?, ?)",
                    [
                        ("Backup semanal de fotos a OMV", (now + timedelta(hours=2)).isoformat(timespec="seconds"), 0, 0, utc_now_iso()),
                        ("Renovar certificado Tailscale / revisar nodos", (now + timedelta(days=1)).isoformat(timespec="seconds"), 0, 0, utc_now_iso()),
                    ],
                )
            if conn.execute("SELECT COUNT(*) FROM gestores").fetchone()[0] == 0:
                conn.executemany(
                    "INSERT INTO gestores (name, owner, status, progress, detail, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    [
                        ("Backup OMV -> NAS Externo", "rsync-agent", "en_curso", 74, "Sincronizando /srv/dev-disk-by-uuid/datos", utc_now_iso()),
                        ("Indexado Nextcloud Fotos", "nextcloud-cron", "completado", 100, "Última ejecución sin errores", utc_now_iso()),
                        ("Gestor de Correos Prioritarios", "mail-watcher", "en_curso", 60, "Monitoreando INBOX cada 60s", utc_now_iso()),
                        ("Actualización Contenedores Docker", "watchtower", "pausado", 35, "Esperando ventana nocturna 03:00", utc_now_iso()),
                    ],
                )

    # --- Todos ---
    def list_todos(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM todos ORDER BY done ASC, id DESC").fetchall()
            return [
                {
                    "id": r["id"],
                    "text": r["text"],
                    "done": bool(r["done"]),
                    "priority": r["priority"],
                    "category": r["category"],
                    "createdAt": r["created_at"],
                }
                for r in rows
            ]

    def create_todo(self, text: str, priority: str = "normal", category: str = "general") -> Dict[str, Any]:
        prio = priority if priority in ("low", "normal", "high") else "normal"
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO todos (text, done, priority, category, created_at) VALUES (?, 0, ?, ?, ?)",
                (text.strip(), prio, category.strip() or "general", now),
            )
            todo_id = cur.lastrowid
        return {"id": todo_id, "text": text.strip(), "done": False, "priority": prio, "category": category.strip() or "general", "createdAt": now}

    def update_todo(self, todo_id: int, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {}
        if "text" in fields and isinstance(fields["text"], str):
            allowed["text"] = fields["text"].strip()
        if "done" in fields:
            allowed["done"] = 1 if bool(fields["done"]) else 0
        if "priority" in fields and fields["priority"] in ("low", "normal", "high"):
            allowed["priority"] = fields["priority"]
        if "category" in fields and isinstance(fields["category"], str):
            allowed["category"] = fields["category"].strip() or "general"
        if not allowed:
            return self.get_todo(todo_id)
        sets = ", ".join(f"{k} = ?" for k in allowed)
        vals = list(allowed.values()) + [todo_id]
        with self._lock, self._connect() as conn:
            cur = conn.execute(f"UPDATE todos SET {sets} WHERE id = ?", vals)
            if cur.rowcount == 0:
                return None
        return self.get_todo(todo_id)

    def get_todo(self, todo_id: int) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            r = conn.execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone()
            if not r:
                return None
            return {
                "id": r["id"],
                "text": r["text"],
                "done": bool(r["done"]),
                "priority": r["priority"],
                "category": r["category"],
                "createdAt": r["created_at"],
            }

    def delete_todo(self, todo_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
            return cur.rowcount > 0

    # --- Reminders ---
    def list_reminders(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM reminders ORDER BY done ASC, due_at ASC").fetchall()
            return [
                {
                    "id": r["id"],
                    "title": r["title"],
                    "dueAt": r["due_at"],
                    "done": bool(r["done"]),
                    "notified": bool(r["notified"]),
                }
                for r in rows
            ]

    def create_reminder(self, title: str, due_at: str) -> Dict[str, Any]:
        now = utc_now_iso()
        due = due_at.strip() or now
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO reminders (title, due_at, done, notified, created_at) VALUES (?, ?, 0, 0, ?)",
                (title.strip(), due, now),
            )
            rem_id = cur.lastrowid
        return {"id": rem_id, "title": title.strip(), "dueAt": due, "done": False, "notified": False}

    def update_reminder(self, rem_id: int, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {}
        if "title" in fields and isinstance(fields["title"], str):
            allowed["title"] = fields["title"].strip()
        if "dueAt" in fields and isinstance(fields["dueAt"], str):
            allowed["due_at"] = fields["dueAt"].strip()
        if "done" in fields:
            allowed["done"] = 1 if bool(fields["done"]) else 0
        if "notified" in fields:
            allowed["notified"] = 1 if bool(fields["notified"]) else 0
        if not allowed:
            return self.get_reminder(rem_id)
        sets = ", ".join(f"{k} = ?" for k in allowed)
        vals = list(allowed.values()) + [rem_id]
        with self._lock, self._connect() as conn:
            cur = conn.execute(f"UPDATE reminders SET {sets} WHERE id = ?", vals)
            if cur.rowcount == 0:
                return None
        return self.get_reminder(rem_id)

    def get_reminder(self, rem_id: int) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            r = conn.execute("SELECT * FROM reminders WHERE id = ?", (rem_id,)).fetchone()
            if not r:
                return None
            return {
                "id": r["id"],
                "title": r["title"],
                "dueAt": r["due_at"],
                "done": bool(r["done"]),
                "notified": bool(r["notified"]),
            }

    def delete_reminder(self, rem_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM reminders WHERE id = ?", (rem_id,))
            return cur.rowcount > 0

    # --- Gestores ---
    def list_gestores(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM gestores ORDER BY id ASC").fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "owner": r["owner"],
                    "status": r["status"],
                    "progress": r["progress"],
                    "detail": r["detail"],
                    "updatedAt": r["updated_at"],
                }
                for r in rows
            ]

    def create_gestor(
        self,
        name: str,
        owner: str = "sistema",
        status: str = "en_curso",
        progress: int = 0,
        detail: str = "",
    ) -> Dict[str, Any]:
        st = status if status in ("en_curso", "pausado", "completado", "alerta") else "en_curso"
        prog = max(0, min(100, int(progress)))
        if prog == 100 and st == "en_curso":
            st = "completado"
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO gestores (name, owner, status, progress, detail, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (name.strip(), owner.strip() or "sistema", st, prog, detail.strip(), now),
            )
            gid = cur.lastrowid
        return {
            "id": gid,
            "name": name.strip(),
            "owner": owner.strip() or "sistema",
            "status": st,
            "progress": prog,
            "detail": detail.strip(),
            "updatedAt": now,
        }

    def update_gestor(self, gid: int, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed: Dict[str, Any] = {}
        if "name" in fields and isinstance(fields["name"], str):
            allowed["name"] = fields["name"].strip()
        if "owner" in fields and isinstance(fields["owner"], str):
            allowed["owner"] = fields["owner"].strip()
        if "status" in fields and fields["status"] in ("en_curso", "pausado", "completado", "alerta"):
            allowed["status"] = fields["status"]
        if "progress" in fields:
            prog = max(0, min(100, int(fields["progress"])))
            allowed["progress"] = prog
            if prog == 100 and "status" not in allowed:
                allowed["status"] = "completado"
        if "detail" in fields and isinstance(fields["detail"], str):
            allowed["detail"] = fields["detail"].strip()
        if not allowed:
            return self.get_gestor(gid)
        allowed["updated_at"] = utc_now_iso()
        sets = ", ".join(f"{k} = ?" for k in allowed)
        vals = list(allowed.values()) + [gid]
        with self._lock, self._connect() as conn:
            cur = conn.execute(f"UPDATE gestores SET {sets} WHERE id = ?", vals)
            if cur.rowcount == 0:
                return None
        return self.get_gestor(gid)

    def get_gestor(self, gid: int) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            r = conn.execute("SELECT * FROM gestores WHERE id = ?", (gid,)).fetchone()
            if not r:
                return None
            return {
                "id": r["id"],
                "name": r["name"],
                "owner": r["owner"],
                "status": r["status"],
                "progress": r["progress"],
                "detail": r["detail"],
                "updatedAt": r["updated_at"],
            }

    def delete_gestor(self, gid: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM gestores WHERE id = ?", (gid,))
            return cur.rowcount > 0

    def log_chat(self, role: str, content: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO chat_log (role, content, created_at) VALUES (?, ?, ?)",
                (role, content, utc_now_iso()),
            )
