"""Configuration loader for OMV-HUB (zero third-party dependencies)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List


def _parse_env_file(env_path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not env_path.is_file():
        return values
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                val = val[1:-1]
            values[key] = val
    except OSError:
        pass
    return values


def _as_bool(value: str, default: bool = False) -> bool:
    if not value:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on", "si", "sí")


@dataclass
class HubConfig:
    host: str = "0.0.0.0"
    port: int = 8088
    api_token: str = ""
    db_path: str = "data/hub.db"
    demo_mode: bool = False
    static_dir: str = ""
    imap_host: str = ""
    imap_port: int = 993
    imap_user: str = ""
    imap_pass: str = ""
    imap_folder: str = "INBOX"
    imap_limit: int = 10
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    nextcloud_url: str = ""
    omv_services: List[str] = field(
        default_factory=lambda: ["nginx", "smbd", "openmediavault-engined"]
    )

    @classmethod
    def load(cls, root_dir: Path | None = None) -> "HubConfig":
        repo_root = root_dir or Path(__file__).resolve().parent.parent
        file_env = _parse_env_file(repo_root / ".env")

        def get(key: str, default: str = "") -> str:
            return os.environ.get(key, file_env.get(key, default))

        raw_services = get("OMV_SERVICES", "nginx,smbd,openmediavault-engined")
        services = [s.strip() for s in raw_services.split(",") if s.strip()]

        db_path = get("HUB_DB_PATH", str(repo_root / "data" / "hub.db"))
        static_dir = get("HUB_STATIC_DIR", str(repo_root))

        return cls(
            host=get("HUB_HOST", "0.0.0.0"),
            port=int(get("HUB_PORT", "8088") or "8088"),
            api_token=get("HUB_API_TOKEN", ""),
            db_path=db_path,
            demo_mode=_as_bool(get("HUB_DEMO_MODE", "0"), False),
            static_dir=static_dir,
            imap_host=get("IMAP_HOST", ""),
            imap_port=int(get("IMAP_PORT", "993") or "993"),
            imap_user=get("IMAP_USER", ""),
            imap_pass=get("IMAP_PASS", ""),
            imap_folder=get("IMAP_FOLDER", "INBOX"),
            imap_limit=int(get("IMAP_LIMIT", "10") or "10"),
            llm_api_key=get("LLM_API_KEY", ""),
            llm_base_url=get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            llm_model=get("LLM_MODEL", "gpt-4o-mini"),
            nextcloud_url=get("NEXTCLOUD_URL", ""),
            omv_services=services,
        )
