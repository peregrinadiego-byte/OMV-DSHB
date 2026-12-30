#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HUB_URL="${OMV_HUB_URL:-https://peregrinadiego-byte.github.io/OMV-DSHB/}"

mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"

chmod +x "$SCRIPT_DIR/omv-hub-cli.py" "$SCRIPT_DIR/omv-hub-notify.py"
ln -sf "$SCRIPT_DIR/omv-hub-cli.py" "$HOME/.local/bin/omv-hub"
echo "✓ CLI instalada en $HOME/.local/bin/omv-hub"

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
echo "✓ Lanzador de escritorio creado en $HOME/.local/share/applications/omv-hub.desktop"

if [[ "${1:-}" == "--with-notify" ]]; then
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

echo "Listo. Configura tu URL con: omv-hub config --set-url http://100.102.68.26:8088"
