# OMV-HUB · Centro Inteligente Multiplataforma

Dashboard y controlador diario inteligente (inspirado en **Dot / Grokbot**) para monitorear tu servidor **OpenMediaVault (OMV)**, revisar **correos recientes (IMAP)**, gestionar **pendientes**, **recordatorios** y seguir en tiempo real el avance de tus **gestores** desde **iPhone (Scriptable + PWA)** y **Ubuntu Linux (Web + CLI + notificaciones)**.

## Arquitectura

```mermaid
flowchart LR
  subgraph OMV["Servidor OpenMediaVault"]
    API["backend/hub_server.py\n(Python 3 stdlib + SQLite)"]
    COL["Collectors:\nOMV / Tailscale / IMAP / Gestores"]
    AI["Asistente Dot/Grokbot\n(NLP Local + LLM opcional)"]
    TS["Tailscale Serve (HTTPS)"]
    COL --> API
    AI --> API
    API --> TS
  end

  subgraph Clients["Clientes Multiplataforma"]
    WEB["Dashboard Web / PWA\n(GitHub Pages o OMV)"]
    IOS["iPhone Scriptable\n(Widgets S/M/L + Interactivo)"]
    UBU["Ubuntu Linux\n(CLI omv-hub + notify-send)"]
  end

  TS --> WEB
  TS --> IOS
  TS --> UBU
```

## Estructura del Proyecto

- `backend/` — Servidor HTTP + API REST en Python 3 puro (sin dependencias `pip`), SQLite, telemetría OMV/Tailscale, lector IMAP y asistente inteligente.
- `index.html`, `assets/`, `manifest.json`, `sw.js` — Dashboard Web/PWA responsivo (iPhone 16 + escritorio Ubuntu 3 columnas) con Modo Demo automático.
- `scriptable/` — Scripts listos para iPhone: `OMV-Hub-Widget.js` (Small/Medium/Large) y `OMV-Hub-Interactive.js` (menú interactivo).
- `linux/` — CLI `omv-hub-cli.py`, notificador `omv-hub-notify.py` y script instalador `install-ubuntu.sh`.
- `tests/` — Suite de pruebas automáticas (`python3 -m unittest`).

## Inicio Rápido

1. **En tu servidor OMV**: copia `.env.example` a `.env`, ajusta tu token/IMAP y ejecuta:
   ```bash
   python3 -m backend.hub_server
   # o con Docker Compose:
   docker compose up -d
   ```
2. **Activa HTTPS con Tailscale** (recomendado para conectar desde GitHub Pages sin errores Mixed Content):
   ```bash
   tailscale serve --bg 8088
   ```
3. **En iPhone**: importa `scriptable/OMV-Hub-Widget.js` y `scriptable/OMV-Hub-Interactive.js` en Scriptable, o abre el Dashboard Web y selecciona *Agregar a inicio*.
4. **En Ubuntu Linux**:
   ```bash
   ./linux/install-ubuntu.sh --with-notify
   omv-hub config --set-url https://tu-nodo.ts.net --set-token TU_TOKEN
   omv-hub brief
   ```

## Nota sobre GitHub Pages (`static.yml` y Jekyll)

No es necesario eliminar `.github/workflows/static.yml`. Lo **optimizamos** para:
- Desactivar Jekyll mediante `.nojekyll` (evita interferencias con archivos o carpetas especiales).
- Publicar únicamente los archivos web seguros (`index.html`, `manifest.json`, `sw.js`, `assets/`, `scriptable/`) desde una carpeta temporal `_site/`, manteniendo `backend/`, `linux/` y `tests/` fuera de la raíz pública web.

## Guías Detalladas

- [Instalación en OpenMediaVault (systemd, Docker, Tailscale HTTPS, IMAP, LLM)](docs/SETUP-OMV.md)
- [Configuración en iPhone (Scriptable + PWA)](docs/SETUP-IPHONE.md)
- [Instalación en Ubuntu Linux (CLI + Escritorio + Notificaciones)](docs/SETUP-UBUNTU.md)
- [Referencia completa de la API REST](docs/API.md)
