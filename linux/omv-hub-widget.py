#!/usr/bin/env python3
"""Native GTK3 Floating Desktop Widget for OMV-HUB (Ubuntu GNOME / Wayland & X11)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

CONFIG_PATH = Path.home() / ".config" / "omv-hub" / "config.json"

CSS = b"""
window, .hub-root {
    background-color: #0b0e13;
    color: #f0f6fc;
    font-family: "Inter", "Ubuntu", sans-serif;
}
.hub-card {
    background-color: #10151e;
    border: 1px solid rgba(88, 166, 255, 0.25);
    border-radius: 14px;
    padding: 12px;
}
.hub-title {
    color: #58a6ff;
    font-weight: 700;
    font-size: 13px;
}
.hub-ts-ok { color: #3fb950; font-size: 11px; font-weight: 600; }
.hub-ts-bad { color: #f85149; font-size: 11px; font-weight: 600; }
.metric-box {
    background-color: #161d29;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 10px;
    padding: 6px 8px;
}
.metric-k { color: #8b949e; font-size: 9px; font-weight: 700; }
.metric-v { color: #f0f6fc; font-size: 13px; font-weight: 700; }
.metric-v-accent { color: #58a6ff; font-size: 13px; font-weight: 700; }
.metric-v-ok { color: #3fb950; font-size: 13px; font-weight: 700; }
.brief-text { color: #c9d1d9; font-size: 11px; }
.section-k { color: #8b949e; font-size: 10px; font-weight: 700; }
.gestor-line { color: #e6edf3; font-size: 11px; }
.reply-text {
    color: #a5d6ff;
    font-size: 11px;
    background-color: #151c27;
    border-radius: 8px;
    padding: 6px 8px;
}
button.hub-icon {
    background: #161d29;
    color: #c9d1d9;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 8px;
    padding: 2px 7px;
    min-height: 22px;
    min-width: 24px;
    font-size: 11px;
}
button.hub-icon:hover { background: #1f293a; color: #ffffff; }
entry.hub-entry {
    background: #0d1117;
    color: #f0f6fc;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 11px;
}
"""


def load_config() -> Tuple[str, str]:
    saved: Dict[str, str] = {}
    if CONFIG_PATH.is_file():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            saved = {}
    url = (os.environ.get("OMV_HUB_URL") or saved.get("url") or "https://hp-nas.tailb16fd4.ts.net:8443").rstrip("/")
    token = (os.environ.get("OMV_HUB_TOKEN") or saved.get("token") or "").strip()
    return url, token


def api_call(url: str, token: str, path: str, method: str = "GET", body: Any = None) -> Dict[str, Any]:
    headers: Dict[str, str] = {}
    if token:
        headers["X-Hub-Token"] = token
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{url}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    if "--test-fetch" in sys.argv:
        url, token = load_config()
        data = api_call(url, token, "/api/hub")
        omv = data.get("omv", {})
        print(
            json.dumps(
                {
                    "ok": True,
                    "hostname": omv.get("hostname"),
                    "cpuPercent": omv.get("cpuPercent"),
                    "ramPercent": omv.get("ramPercent"),
                    "diskPercent": omv.get("diskPercent"),
                    "unreadMail": data.get("mail", {}).get("unreadCount", 0),
                    "engine": data.get("briefing", {}).get("engine"),
                },
                ensure_ascii=False,
            )
        )
        return

    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, GLib, Gtk  # type: ignore

    class HubWidgetWindow(Gtk.Window):
        def __init__(self) -> None:
            super().__init__(title="OMV Hub Widget")
            self.url, self.token = load_config()
            self.pinned = True

            self.set_decorated(False)
            self.set_resizable(False)
            self.set_default_size(345, 10)
            self.set_keep_above(True)
            self.set_skip_taskbar_hint(True)
            self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
            self.get_style_context().add_class("hub-root")

            provider = Gtk.CssProvider()
            provider.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_screen(
                Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            self.connect("button-press-event", self._on_button_press)
            self.connect("destroy", Gtk.main_quit)

            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            card.get_style_context().add_class("hub-card")
            self.add(card)

            # Header
            head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            title = Gtk.Label(label="● OMV Hub")
            title.get_style_context().add_class("hub-title")
            title.set_xalign(0)
            head.pack_start(title, False, False, 0)

            self.ts_lbl = Gtk.Label(label="TS …")
            self.ts_lbl.get_style_context().add_class("hub-ts-ok")
            head.pack_start(self.ts_lbl, True, True, 4)

            self.pin_btn = self._icon_btn("📌", "Siempre encima", self._toggle_pin)
            head.pack_end(self._icon_btn("✕", "Cerrar", lambda *_: Gtk.main_quit()), False, False, 0)
            head.pack_end(self._icon_btn("↗", "Abrir Dashboard Web", self._open_web), False, False, 0)
            head.pack_end(self._icon_btn("↻", "Actualizar", lambda *_: self.refresh_async()), False, False, 0)
            head.pack_end(self.pin_btn, False, False, 0)
            card.pack_start(head, False, False, 0)

            # Metrics row
            metrics = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            metrics.set_homogeneous(True)
            self.v_cpu = self._metric_tile(metrics, "CPU", "--", "metric-v")
            self.v_ram = self._metric_tile(metrics, "RAM", "--", "metric-v")
            self.v_disk = self._metric_tile(metrics, "DISCO", "--", "metric-v")
            self.v_mail = self._metric_tile(metrics, "MAIL", "0", "metric-v-accent")
            self.v_todos = self._metric_tile(metrics, "TAREAS", "0", "metric-v-ok")
            card.pack_start(metrics, False, False, 0)

            # Briefing
            self.brief_lbl = Gtk.Label(label="Conectando con hp-nas…")
            self.brief_lbl.get_style_context().add_class("brief-text")
            self.brief_lbl.set_xalign(0)
            self.brief_lbl.set_line_wrap(True)
            self.brief_lbl.set_max_width_chars(44)
            card.pack_start(self.brief_lbl, False, False, 0)

            # Gestores
            self.gest_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            card.pack_start(self.gest_box, False, False, 0)

            # Quick assistant chat
            chat_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            self.entry = Gtk.Entry()
            self.entry.set_placeholder_text("Preguntar a Dot/Grokbot o agregar pendiente…")
            self.entry.get_style_context().add_class("hub-entry")
            self.entry.connect("activate", self._on_send)
            chat_row.pack_start(self.entry, True, True, 0)
            chat_row.pack_end(self._icon_btn("➤", "Enviar", self._on_send), False, False, 0)
            card.pack_start(chat_row, False, False, 0)

            self.reply_lbl = Gtk.Label(label="")
            self.reply_lbl.get_style_context().add_class("reply-text")
            self.reply_lbl.set_xalign(0)
            self.reply_lbl.set_line_wrap(True)
            self.reply_lbl.set_max_width_chars(44)
            self.reply_lbl.set_no_show_all(True)
            card.pack_start(self.reply_lbl, False, False, 0)

            self.show_all()
            self.refresh_async()
            GLib.timeout_add_seconds(30, self._periodic_refresh)

        def _icon_btn(self, text: str, tooltip: str, cb) -> Gtk.Button:
            btn = Gtk.Button(label=text)
            btn.set_tooltip_text(tooltip)
            btn.get_style_context().add_class("hub-icon")
            btn.connect("clicked", cb)
            return btn

        def _metric_tile(self, parent: Gtk.Box, label: str, initial: str, val_cls: str) -> Gtk.Label:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            box.get_style_context().add_class("metric-box")
            k = Gtk.Label(label=label)
            k.get_style_context().add_class("metric-k")
            v = Gtk.Label(label=initial)
            v.get_style_context().add_class(val_cls)
            box.pack_start(k, False, False, 0)
            box.pack_start(v, False, False, 0)
            parent.pack_start(box, True, True, 0)
            return v

        def _on_button_press(self, widget, event) -> bool:
            if event.button == 1 and not isinstance(widget.get_focus(), Gtk.Entry):
                self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
                return True
            return False

        def _toggle_pin(self, *_) -> None:
            self.pinned = not self.pinned
            self.set_keep_above(self.pinned)
            self.pin_btn.set_label("📌" if self.pinned else "📍")

        def _open_web(self, *_) -> None:
            subprocess.Popen(["xdg-open", self.url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def _periodic_refresh(self) -> bool:
            self.refresh_async()
            return True

        def refresh_async(self) -> None:
            def worker() -> None:
                try:
                    self.url, self.token = load_config()
                    data = api_call(self.url, self.token, "/api/hub")
                    GLib.idle_add(self._apply_data, data)
                except Exception as exc:
                    GLib.idle_add(self._apply_error, str(exc))

            threading.Thread(target=worker, daemon=True).start()

        def _apply_data(self, data: Dict[str, Any]) -> bool:
            omv = data.get("omv", {})
            ts = omv.get("tailscale", {})
            ts_ok = bool(ts.get("connected"))
            self.ts_lbl.set_text(f"TS {ts.get('pingMs') or ''}ms" if ts_ok else "TS off")
            ctx = self.ts_lbl.get_style_context()
            ctx.remove_class("hub-ts-ok" if not ts_ok else "hub-ts-bad")
            ctx.add_class("hub-ts-ok" if ts_ok else "hub-ts-bad")

            self.v_cpu.set_text(f"{omv.get('cpuPercent', '--')}%")
            self.v_ram.set_text(f"{omv.get('ramPercent', '--')}%")
            self.v_disk.set_text(f"{omv.get('diskPercent', '--')}%")
            self.v_mail.set_text(str(data.get("mail", {}).get("unreadCount", 0)))
            pending = [t for t in data.get("todos", []) if not t.get("done")]
            self.v_todos.set_text(str(len(pending)))

            brief = data.get("briefing", {})
            eng = str(brief.get("engine", "local")).upper()
            self.brief_lbl.set_text(f"[{eng}] {brief.get('headline', '')}")

            for child in self.gest_box.get_children():
                self.gest_box.remove(child)
            gestores = data.get("gestores", [])[:3]
            if gestores:
                hdr = Gtk.Label(label="GESTORES")
                hdr.get_style_context().add_class("section-k")
                hdr.set_xalign(0)
                self.gest_box.pack_start(hdr, False, False, 0)
                for g in gestores:
                    lbl = Gtk.Label(label=f"• {g.get('name')} — {g.get('progress', 0)}% ({g.get('status')})")
                    lbl.get_style_context().add_class("gestor-line")
                    lbl.set_xalign(0)
                    self.gest_box.pack_start(lbl, False, False, 0)
                self.gest_box.show_all()
            return False

        def _apply_error(self, msg: str) -> bool:
            self.ts_lbl.set_text("Sin enlace")
            self.brief_lbl.set_text(f"Error: {msg[:120]}")
            return False

        def _on_send(self, *_) -> None:
            msg = self.entry.get_text().strip()
            if not msg:
                return
            self.entry.set_text("")
            self.reply_lbl.set_text("Pensando…")
            self.reply_lbl.show()

            def worker() -> None:
                try:
                    res = api_call(self.url, self.token, "/api/assistant/chat", "POST", {"message": msg})
                    reply = res.get("reply", "Listo.")
                    GLib.idle_add(self._show_reply, reply, bool(res.get("hubUpdated")))
                except Exception as exc:
                    GLib.idle_add(self._show_reply, f"Error: {exc}", False)

            threading.Thread(target=worker, daemon=True).start()

        def _show_reply(self, text: str, refresh: bool) -> bool:
            self.reply_lbl.set_text(text)
            self.reply_lbl.show()
            if refresh:
                self.refresh_async()
            return False

    HubWidgetWindow()
    Gtk.main()


if __name__ == "__main__":
    main()
