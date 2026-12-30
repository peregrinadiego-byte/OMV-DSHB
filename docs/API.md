# Referencia de API REST · OMV-HUB

Autenticación (cuando `HUB_API_TOKEN` está definido en el servidor):
- Header `X-Hub-Token: <token>` o `Authorization: Bearer <token>`.
- Todos los endpoints incluyen cabeceras CORS (`Access-Control-Allow-Origin: *`).

## Endpoints

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Estado del servicio (público). |
| `GET` | `/status.json` | Telemetría compatible con el formato original (`omb`, `nextcloud`, `tailscale`, `servicesActive`). |
| `GET` | `/api/hub` | Snapshot unificado: `briefing`, `omv`, `mail`, `todos`, `reminders`, `gestores`. |
| `GET` | `/api/todos` | Lista de pendientes. |
| `POST` | `/api/todos` | Crea pendiente: `{"text": "...", "priority": "normal", "category": "general"}`. |
| `PATCH` | `/api/todos/{id}` | Actualiza pendiente: `{"done": true, "text": "...", "priority": "high"}`. |
| `DELETE` | `/api/todos/{id}` | Elimina pendiente. |
| `GET` | `/api/reminders` | Lista de recordatorios. |
| `POST` | `/api/reminders` | Crea recordatorio: `{"title": "...", "dueAt": "ISO8601"}`. |
| `PATCH` | `/api/reminders/{id}` | Actualiza recordatorio (`done`, `notified`, `title`, `dueAt`). |
| `DELETE` | `/api/reminders/{id}` | Elimina recordatorio. |
| `GET` | `/api/gestores` | Lista de gestores monitoreados. |
| `POST` | `/api/gestores` | Crea gestor: `{"name": "...", "owner": "agente", "progress": 0, "status": "en_curso", "detail": ""}`. |
| `PATCH` | `/api/gestores/{id}` | Actualiza avance/estado (`progress`, `status`, `detail`, `name`). |
| `DELETE` | `/api/gestores/{id}` | Elimina gestor. |
| `GET` | `/api/mail` | Correos recientes (cache 60s). |
| `POST` | `/api/mail/refresh` | Fuerza recarga desde IMAP. |
| `POST` | `/api/assistant/chat` | Envía mensaje al asistente Dot/Grokbot: `{"message": "..."}`. |
