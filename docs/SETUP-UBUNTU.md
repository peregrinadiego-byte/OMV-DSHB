# Instalación en Ubuntu Linux

## Instalación Automática

```bash
cd /home/diego/Documentos/Antigravitydpg/HUB-OMV
./linux/install-ubuntu.sh --with-notify
```

Esto instala:
- Comando `omv-hub` en `~/.local/bin/omv-hub`
- Lanzador de escritorio **OMV Hub** en `~/.local/share/applications/omv-hub.desktop`
- Timer de usuario `systemd` (`omv-hub-notify.timer`) que revisa alertas de OMV y recordatorios vencidos cada 5 minutos y muestra notificaciones nativas con `notify-send`.

## Configuración Inicial

```bash
omv-hub config --set-url https://tu-nodo.ts.net --set-token TU_TOKEN
```

## Ejemplos de Uso

```bash
omv-hub status
omv-hub brief
omv-hub mail --refresh
omv-hub todos list
omv-hub todos add "Revisar SMART de discos" --priority high
omv-hub reminders add "Backup semanal" --due "2026-12-31T18:00:00Z"
omv-hub gestores list
omv-hub gestores update 1 --progress 85 --detail "Casi terminado"
omv-hub ask "agrega pendiente revisar contenedores docker"
omv-hub watch --interval 10
```
