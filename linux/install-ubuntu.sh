#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HUB_URL="${OMV_HUB_URL:-https://peregrinadiego-byte.github.io/OMV-DSHB/}"

WITH_NOTIFY=0
WITH_AUTOSTART=0
for arg in "$@"; do
  case "$arg" in
    --with-notify) WITH_NOTIFY=1 ;;
    --with-autostart) WITH_AUTOSTART=1 ;;
  esac
done

mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"

chmod +x "$SCRIPT_DIR/omv-hub-cli.py" "$SCRIPT_DIR/omv-hub-notify.py" "$SCRIPT_DIR/omv-hub-widget.py"
ln -sf "$SCRIPT_DIR/omv-hub-cli.py" "$HOME/.local/bin/omv-hub"
ln -sf "$SCRIPT_DIR/omv-hub-widget.py" "$HOME/.local/bin/omv-hub-widget"
echo "✓ CLI instalada en $HOME/.local/bin/omv-hub"
echo "✓ Widget flotante instalado en $HOME/.local/bin/omv-hub-widget"

cat > "$HOME/.local/share/applications/omv-hub.desktop" <<EOF
[Desktop Entry]
Name=OMV Hub
Comment=Centro Inteligente OpenMediaVault (Dot/Grokbot)
Exec=xdg-open ${HUB_URL}
Icon=network-server
Terminal=false
Type=Application
Categories=Utility;Network;
EOF
echo "✓ Lanzador web creado en $HOME/.local/share/applications/omv-hub.desktop"

cat > "$HOME/.local/share/applications/omv-hub-widget.desktop" <<EOF
[Desktop Entry]
Name=OMV Hub Widget
Comment=Widget flotante de escritorio para OpenMediaVault
Exec=$HOME/.local/bin/omv-hub-widget
Icon=utilities-system-monitor
Terminal=false
Type=Application
Categories=Utility;System;
EOF
echo "✓ Lanzador de widget creado en $HOME/.local/share/applications/omv-hub-widget.desktop"

if [[ "$WITH_AUTOSTART" -eq 1 ]]; then
  mkdir -p "$HOME/.config/autostart"
  cp "$HOME/.local/share/applications/omv-hub-widget.desktop" "$HOME/.config/autostart/omv-hub-widget.desktop"
  echo "✓ Autoinicio del widget activado en $HOME/.config/autostart/omv-hub-widget.desktop"
fi

if [[ "$WITH_NOTIFY" -eq 1 ]]; then
  mkdir -p "$HOME/.config/systemd/user"
  cat > "$HOME/.config/systemd/user/omv-hub-notify.service" <<EOF
[Unit]
Description=OMV Hub Desktop Notifications

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 ${SCRIPT_DIR}/omv-hub-notify.py
EOF

  cat > "$HOME/.config/systemd/user/omv-hub-notify.timer" <<EOF
[Unit]
Description=Run OMV Hub Desktop Notifications every 5 minutes

[Timer]
OnBootSec=1min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
EOF

  systemctl --user daemon-reload
  systemctl --user enable --now omv-hub-notify.timer
  echo "✓ Timer systemd de notificaciones activado (cada 5 min)"
fi

echo "Listo. Lanza el widget con: omv-hub-widget &"
