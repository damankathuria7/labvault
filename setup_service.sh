#!/bin/bash
# LabVault — Systemd Service Setup Script
# Run this as root or with sudo on the lab machine

set -e

# Configuration — edit these if needed
LABVAULT_DIR="$(cd "$(dirname "$0")" && pwd)"
LABVAULT_USER="$(whoami)"
LABVAULT_PORT=5050
PYTHON_BIN="$(which python3)"

echo "============================================"
echo "  LabVault Service Installer"
echo "============================================"
echo ""
echo "  Install directory: $LABVAULT_DIR"
echo "  Run as user:       $LABVAULT_USER"
echo "  Python:            $PYTHON_BIN"
echo "  Port:              $LABVAULT_PORT"
echo ""

# Step 1: Install dependencies offline
if [ -d "$LABVAULT_DIR/packages" ]; then
    echo "[1/4] Installing dependencies from offline packages..."
    pip3 install --no-index --find-links="$LABVAULT_DIR/packages/" -r "$LABVAULT_DIR/requirements.txt"
else
    echo "[1/4] Installing dependencies (online)..."
    pip3 install -r "$LABVAULT_DIR/requirements.txt"
fi

# Step 2: Create systemd service file
echo "[2/4] Creating systemd service..."
sudo tee /etc/systemd/system/labvault.service > /dev/null <<EOF
[Unit]
Description=LabVault Password Manager
After=network.target

[Service]
Type=simple
User=$LABVAULT_USER
WorkingDirectory=$LABVAULT_DIR
ExecStart=$PYTHON_BIN $LABVAULT_DIR/app.py
Restart=always
RestartSec=5
Environment=PM_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")

[Install]
WantedBy=multi-user.target
EOF

# Step 3: Enable and start
echo "[3/4] Enabling and starting service..."
sudo systemctl daemon-reload
sudo systemctl enable labvault
sudo systemctl start labvault

# Step 4: Verify
echo "[4/4] Verifying..."
sleep 2
if sudo systemctl is-active --quiet labvault; then
    echo ""
    echo "============================================"
    echo "  LabVault is running!"
    echo "============================================"
    echo ""
    echo "  Access it at: http://$(hostname -I | awk '{print $1}'):$LABVAULT_PORT"
    echo ""
    echo "  Default login:"
    echo "    Username: admin"
    echo "    Password: ChangeMe!2026"
    echo ""
    echo "  CHANGE THE DEFAULT PASSWORD IMMEDIATELY."
    echo ""
    echo "  Useful commands:"
    echo "    sudo systemctl status labvault    — check status"
    echo "    sudo systemctl restart labvault   — restart"
    echo "    sudo systemctl stop labvault      — stop"
    echo "    sudo journalctl -u labvault -f    — view logs"
    echo ""
else
    echo ""
    echo "  [ERROR] Service failed to start."
    echo "  Check logs: sudo journalctl -u labvault -e"
    echo ""
    exit 1
fi
