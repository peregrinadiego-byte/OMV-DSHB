"""Unit & integration tests for OMV-HUB API."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from backend.config import HubConfig
from backend.hub_server import create_server


class TestHubAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.token = "test-secret-token"
        cfg = HubConfig(
            host="127.0.0.1",
            port=0,
            api_token=cls.token,
            db_path=str(Path(cls._tmpdir.name) / "test.db"),
            demo_mode=True,
            static_dir=str(Path(__file__).resolve().parent.parent),
        )
        cls.server, cls.app = create_server(cfg)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmpdir.cleanup()

    def _req(self, method: str, path: str, body=None, auth: bool = True):
        headers = {}
        if auth:
            headers["X-Hub-Token"] = self.token
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, dict(resp.headers), json.loads(raw) if raw else None
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8")
            return err.code, dict(err.headers), json.loads(raw) if raw else None

    def test_health_is_public(self) -> None:
        status, headers, data = self._req("GET", "/api/health", auth=False)
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")

    def test_auth_required_on_hub(self) -> None:
        status, _, _ = self._req("GET", "/api/hub", auth=False)
        self.assertEqual(status, 401)

    def test_legacy_status_json(self) -> None:
        status, _, data = self._req("GET", "/status.json")
        self.assertEqual(status, 200)
        self.assertIn("omb", data)
        self.assertIn("tailscale", data)
        self.assertIn("nextcloud", data)
        self.assertIn("servicesActive", data)

    def test_hub_snapshot_contract(self) -> None:
        status, _, data = self._req("GET", "/api/hub")
        self.assertEqual(status, 200)
        for key in ("generatedAt", "briefing", "omv", "mail", "todos", "reminders", "gestores"):
            self.assertIn(key, data)
        self.assertGreaterEqual(len(data["gestores"]), 1)

    def test_todos_crud(self) -> None:
        status, _, created = self._req("POST", "/api/todos", {"text": "Probar API", "priority": "high"})
        self.assertEqual(status, 201)
        tid = created["id"]
        status, _, updated = self._req("PATCH", f"/api/todos/{tid}", {"done": True})
        self.assertEqual(status, 200)
        self.assertTrue(updated["done"])
        status, _, deleted = self._req("DELETE", f"/api/todos/{tid}")
        self.assertEqual(status, 200)
        self.assertTrue(deleted["deleted"])

    def test_reminders_crud(self) -> None:
        status, _, created = self._req("POST", "/api/reminders", {"title": "Pagar luz", "dueAt": "2026-12-31T10:00:00Z"})
        self.assertEqual(status, 201)
        rid = created["id"]
        status, _, updated = self._req("PATCH", f"/api/reminders/{rid}", {"notified": True, "done": True})
        self.assertEqual(status, 200)
        self.assertTrue(updated["notified"])
        status, _, _ = self._req("DELETE", f"/api/reminders/{rid}")
        self.assertEqual(status, 200)

    def test_gestores_crud(self) -> None:
        status, _, created = self._req("POST", "/api/gestores", {"name": "Sync Fotos", "owner": "rclone", "progress": 20})
        self.assertEqual(status, 201)
        gid = created["id"]
        status, _, updated = self._req("PATCH", f"/api/gestores/{gid}", {"progress": 100})
        self.assertEqual(status, 200)
        self.assertEqual(updated["status"], "completado")
        status, _, _ = self._req("DELETE", f"/api/gestores/{gid}")
        self.assertEqual(status, 200)

    def test_assistant_chat_creates_todo(self) -> None:
        status, _, res = self._req("POST", "/api/assistant/chat", {"message": "agrega pendiente revisar respaldo"})
        self.assertEqual(status, 200)
        self.assertTrue(res["hubUpdated"])
        self.assertGreaterEqual(len(res["actionsTaken"]), 1)

    def test_cors_options_preflight(self) -> None:
        status, headers, _ = self._req("OPTIONS", "/api/hub", auth=False)
        self.assertEqual(status, 204)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")


if __name__ == "__main__":
    unittest.main()
