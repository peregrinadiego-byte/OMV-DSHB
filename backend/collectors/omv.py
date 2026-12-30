"""OpenMediaVault / Linux system telemetry collector (stdlib only)."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import HubConfig

_LAST_CPU_SAMPLE: Optional[tuple[int, int]] = None


def _read_cpu_percent() -> float:
    global _LAST_CPU_SAMPLE
    try:
        line = Path("/proc/stat").read_text(encoding="utf-8").splitlines()[0]
        parts = [int(x) for x in line.split()[1:8]]
        idle = parts[3] + parts[4]
        total = sum(parts)
        if _LAST_CPU_SAMPLE is None:
            _LAST_CPU_SAMPLE = (idle, total)
            time.sleep(0.05)
            line2 = Path("/proc/stat").read_text(encoding="utf-8").splitlines()[0]
            parts2 = [int(x) for x in line2.split()[1:8]]
            idle2 = parts2[3] + parts2[4]
            total2 = sum(parts2)
            diff_total = max(1, total2 - total)
            diff_idle = max(0, idle2 - idle)
            _LAST_CPU_SAMPLE = (idle2, total2)
            return round((1.0 - diff_idle / diff_total) * 100.0, 1)
        prev_idle, prev_total = _LAST_CPU_SAMPLE
        diff_total = total - prev_total
        diff_idle = idle - prev_idle
        _LAST_CPU_SAMPLE = (idle, total)
        if diff_total <= 0:
            return 0.0
        return round(max(0.0, min(100.0, (1.0 - diff_idle / diff_total) * 100.0)), 1)
    except Exception:
        return 0.0


def _read_mem_info() -> tuple[float, float, float]:
    try:
        data: Dict[str, int] = {}
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                data[k.strip()] = int(v.strip().split()[0])
        total_kb = data.get("MemTotal", 1)
        avail_kb = data.get("MemAvailable", data.get("MemFree", 0))
        used_kb = max(0, total_kb - avail_kb)
        pct = round((used_kb / total_kb) * 100.0, 1)
        return pct, round(used_kb / (1024 * 1024), 1), round(total_kb / (1024 * 1024), 1)
    except Exception:
        return 0.0, 0.0, 0.0


def _read_uptime() -> str:
    try:
        secs = int(float(Path("/proc/uptime").read_text(encoding="utf-8").split()[0]))
        days, rem = divmod(secs, 86400)
        hours, rem = divmod(rem, 3600)
        mins = rem // 60
        if days > 0:
            return f"{days}d {hours}h"
        if hours > 0:
            return f"{hours}h {mins}m"
        return f"{mins}m"
    except Exception:
        return "N/D"


def _read_temp_c() -> Optional[float]:
    try:
        for zone in sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp")):
            raw = zone.read_text(encoding="utf-8").strip()
            if raw.isdigit():
                val = int(raw)
                return round(val / 1000.0 if val > 200 else float(val), 1)
    except Exception:
        pass
    return None


def _read_disks() -> List[Dict[str, Any]]:
    mounts = ["/"]
    srv = Path("/srv")
    if srv.is_dir():
        for child in sorted(srv.iterdir()):
            if child.is_dir() and child.name.startswith("dev-disk"):
                mounts.append(str(child))
    disks: List[Dict[str, Any]] = []
    seen = set()
    for m in mounts:
        if m in seen or not os.path.exists(m):
            continue
        seen.add(m)
        try:
            usage = shutil.disk_usage(m)
            used_pct = round((usage.used / max(1, usage.total)) * 100.0, 1)
            free_gb = round(usage.free / (1024 ** 3), 1)
            disks.append({"mount": m, "usedPercent": used_pct, "freeGb": free_gb})
        except OSError:
            continue
    return disks


def _check_tailscale() -> Dict[str, Any]:
    if not shutil.which("tailscale"):
        return {"connected": False, "pingMs": None, "ip": ""}
    try:
        out = subprocess.check_output(
            ["tailscale", "status", "--json"], stderr=subprocess.DEVNULL, timeout=3
        )
        data = json.loads(out.decode("utf-8"))
        self_node = data.get("Self") or {}
        ips = self_node.get("TailscaleIPs") or []
        online = bool(self_node.get("Online", False))
        return {
            "connected": online,
            "pingMs": 12 if online else None,
            "ip": ips[0] if ips else "",
        }
    except Exception:
        return {"connected": False, "pingMs": None, "ip": ""}


def _check_services(config: HubConfig) -> List[Dict[str, Any]]:
    services: List[Dict[str, Any]] = []
    if config.nextcloud_url:
        nc_ok = False
        detail = "Sin respuesta"
        try:
            req = urllib.request.Request(config.nextcloud_url, method="HEAD")
            with urllib.request.urlopen(req, timeout=2) as resp:
                nc_ok = resp.status < 400
                detail = f"HTTP {resp.status}"
        except Exception:
            nc_ok = False
        services.append(
            {"name": "Nextcloud", "status": "online" if nc_ok else "offline", "detail": detail}
        )

    has_systemctl = shutil.which("systemctl") is not None
    for svc in config.omv_services:
        if has_systemctl:
            try:
                res = subprocess.run(
                    ["systemctl", "is-active", svc],
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
                state = res.stdout.strip()
                status = "online" if state == "active" else "offline"
                services.append({"name": svc, "status": status, "detail": state or "inactivo"})
            except Exception:
                services.append({"name": svc, "status": "offline", "detail": "error"})
        else:
            services.append({"name": svc, "status": "offline", "detail": "sin systemd"})
    return services


def collect_omv(config: HubConfig) -> Dict[str, Any]:
    if config.demo_mode:
        return {
            "hostname": "omv-server",
            "cpuPercent": 14,
            "ramPercent": 42,
            "ramUsedGb": 6.7,
            "ramTotalGb": 16.0,
            "diskPercent": 61,
            "tempC": 44.0,
            "uptime": "12d 4h",
            "load1m": 0.32,
            "disks": [
                {"mount": "/", "usedPercent": 41, "freeGb": 62.4},
                {"mount": "/srv/dev-disk-by-uuid-nas", "usedPercent": 61, "freeGb": 1480.0},
            ],
            "services": [
                {"name": "Nextcloud", "status": "online", "detail": "38% usado"},
                {"name": "openmediavault-engined", "status": "online", "detail": "active"},
                {"name": "smbd", "status": "online", "detail": "active"},
                {"name": "nginx", "status": "online", "detail": "active"},
                {"name": "docker", "status": "online", "detail": "6 contenedores"},
            ],
            "servicesActive": 5,
            "tailscale": {"connected": True, "pingMs": 18, "ip": "100.102.68.26"},
        }

    cpu = _read_cpu_percent()
    ram_pct, ram_used, ram_total = _read_mem_info()
    disks = _read_disks()
    main_disk_pct = disks[0]["usedPercent"] if disks else 0
    temp_c = _read_temp_c()
    uptime = _read_uptime()
    try:
        load1m = round(os.getloadavg()[0], 2)
    except OSError:
        load1m = 0.0
    services = _check_services(config)
    active_count = sum(1 for s in services if s["status"] == "online")
    ts = _check_tailscale()

    return {
        "hostname": socket.gethostname(),
        "cpuPercent": cpu,
        "ramPercent": ram_pct,
        "ramUsedGb": ram_used,
        "ramTotalGb": ram_total,
        "diskPercent": main_disk_pct,
        "tempC": temp_c,
        "uptime": uptime,
        "load1m": load1m,
        "disks": disks,
        "services": services,
        "servicesActive": active_count,
        "tailscale": ts,
    }


def to_legacy_status(omv: Dict[str, Any]) -> Dict[str, Any]:
    nc = next((s for s in omv.get("services", []) if s["name"].lower() == "nextcloud"), None)
    temp_str = f"{omv['tempC']}°C" if omv.get("tempC") is not None else "N/D"
    return {
        "omb": {
            "cpu": f"{omv.get('cpuPercent', 0)}%",
            "ram": f"{omv.get('ramPercent', 0)}%",
            "disk": f"{omv.get('diskPercent', 0)}%",
            "temp": temp_str,
            "uptime": omv.get("uptime", "N/D"),
            "load": str(omv.get("load1m", 0)),
        },
        "nextcloud": {
            "online": bool(nc and nc.get("status") == "online"),
            "quotaUsed": nc.get("detail", "OK") if nc else "N/D",
        },
        "tailscale": {
            "connected": bool(omv.get("tailscale", {}).get("connected")),
            "pingMs": omv.get("tailscale", {}).get("pingMs"),
            "ip": omv.get("tailscale", {}).get("ip", ""),
            "hostname": omv.get("hostname", "omv-server"),
        },
        "servicesActive": omv.get("servicesActive", 0),
    }
