#!/bin/bash
# Pasang RusaAi sebagai layanan systemd di host gratis yang sah
# (Oracle Always Free A1 / GCP e2-micro). Jalankan di VM, bukan di Colab.
# Prasyarat: repo RusaAi sudah di-clone ke /opt/rusaai, python3 tersedia.
set -euo pipefail
APP_DIR="${APP_DIR:-/opt/rusaai}"
DATA_DIR="${DATA_DIR:-/var/lib/rusaai}"
sudo mkdir -p "$DATA_DIR/checkpoints"
sudo tee /etc/systemd/system/rusaai.service >/dev/null <<EOF
[Unit]
Description=RusaAi backend
After=network-online.target
[Service]
WorkingDirectory=$APP_DIR
ExecStart=/usr/bin/python3 $APP_DIR/start.py
Restart=on-failure
RestartSec=5
# checkpoint state sebelum berhenti (SIGTERM)
ExecStop=/usr/bin/python3 $APP_DIR/ketahanan.py checkpoint $DATA_DIR/state $DATA_DIR/checkpoints
Environment=RUSAAI_DATA_DIR=$DATA_DIR
[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now rusaai
sleep 3
systemctl is-active rusaai && curl -sf http://127.0.0.1:8765/health && echo " HEALTH OK"
echo "Alamat tetap: pasang Cloudflare Tunnel bernama (cloudflared) atau Tailscale;"
echo "jangan buka port publik langsung. Backup: cron checkpoint ke Drive/Object Storage."
