#!/usr/bin/env python3
"""Ubuntu desktop notification daemon script for OMV-HUB alerts & due reminders."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "omv-hub" / "config.json"


def notify(title: str, body: str, urgency: str = "normal") -> None:
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-u", urgency, title, body], check=False)
    else:
        print(f"[{urgency.upper()}] {title}: {body}")


def main() -> None:
    saved = {}
    if CONFIG_PATH.is_file():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            saved = {}
    url = (os.environ.get("OMV_HUB_URL") or saved.get("url") or "http://100.102.68.26:8088").rstrip("/")
    token = os.environ.get("OMV_HUB_TOKEN") or saved.get("token") or ""
    headers = {"X-Hub-Token": token} if token else {}

    req = urllib.request.Request(f"{url}/api/hub", headers=headers)
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    for alert in data.get("briefing", {}).get("alerts", []):
        notify("OMV Hub · Alerta", alert, urgency="critical")

    now = datetime.now(timezone.utc)
    for rem in data.get("reminders", []):
        if rem.get("done") or rem.get("notified"):
            continue
        try:
            due = datetime.fromisoformat(str(rem.get("dueAt", "")).replace("Z", "+00:00"))
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
            if due <= now:
                notify("OMV Hub · Recordatorio", rem.get("title", "Recordatorio"), urgency="normal")
                patch_req = urllib.request.Request(
                    f"{url}/api/reminders/{rem['id']}",
                    data=json.dumps({"notified": True}).encode("utf-8"),
                    headers={**headers, "Content-Type": "application/json"},
                    method="PATCH",
                )
                urllib.request.urlopen(patch_req, timeout=5).close()
        except Exception:
            continue


if __name__ == "__main__":
    main()
