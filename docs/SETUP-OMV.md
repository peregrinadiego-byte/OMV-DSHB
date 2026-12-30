# Configuración en OpenMediaVault (OMV)

## Opción A: Ejecución directa con `systemd` (sin Docker, cero `pip`)

En OpenMediaVault (Debian mínimo), `git` no viene preinstalado por defecto. Instala `git` y `nano` primero:

```bash
sudo apt-get update && sudo apt-get install -y git nano
sudo git clone https://github.com/peregrinadiego-byte/OMV-DSHB.git /opt/omv-hub
cd /opt/omv-hub
sudo cp .env.example .env
sudo nano .env
```

> **Alternativa sin instalar `git`** (usando `curl` + `tar`):
> ```bash
> sudo mkdir -p /opt/omv-hub
> curl -fsSL https://github.com/peregrinadiego-byte/OMV-DSHB/archive/refs/heads/main.tar.gz | sudo tar -xz --strip-components=1 -C /opt/omv-hub
> cd /opt/omv-hub && sudo cp .env.example .env && sudo nano .env
> ```

Instala el servicio:
```bash
sudo cp backend/omv-hub.service /etc/systemd/system/omv-hub.service
sudo systemctl daemon-reload
sudo systemctl enable --now omv-hub
sudo systemctl status omv-hub
```

## Opción B: Docker Compose (OMV Compose Plugin)

```bash
cp .env.example .env
docker compose up -d --build
```

## Activar HTTPS en Tailscale (Resuelve Mixed Content en GitHub Pages)

GitHub Pages corre bajo `https://`. Si el navegador intenta consultar `http://100.102.68.26:8088`, Safari/Chrome bloqueará la petición por *Mixed Content*. Solución recomendada (sin abrir puertos al internet público):

```bash
sudo tailscale serve --bg 8088
tailscale serve status
```

Esto genera una URL HTTPS válida `https://<tu-servidor>.<tu-tailnet>.ts.net` que puedes pegar en la **Configuración** del Hub, en Scriptable y en Ubuntu CLI.

## Configurar Correo Reciente (IMAP)

En `.env`:
- **Gmail**: activa verificación en 2 pasos y crea una *Contraseña de aplicación*:
  - `IMAP_HOST=imap.gmail.com`, `IMAP_PORT=993`, `IMAP_USER=tu@gmail.com`, `IMAP_PASS=xxxx xxxx xxxx xxxx`
- **iCloud Mail**:
  - `IMAP_HOST=imap.mail.me.com`, `IMAP_PORT=993`

## Activar LLM Opcional (Grok / OpenAI / Ollama)

El asistente funciona 100% en local sin llaves. Si deseas respuestas generativas avanzadas estilo Dot/Grokbot, configura en `.env`:

```env
# Grok (xAI)
LLM_API_KEY=xai-...
LLM_BASE_URL=https://api.x.ai/v1
LLM_MODEL=grok-2-latest

# O bien Ollama local:
# LLM_API_KEY=ollama
# LLM_BASE_URL=http://127.0.0.1:11434/v1
# LLM_MODEL=llama3.2
```
