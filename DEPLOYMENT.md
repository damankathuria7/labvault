# LabVault — Zone D Deployment Guide

This guide walks you through deploying LabVault on a Linux machine in a disconnected (air-gapped) lab environment.

## Prerequisites

On the host machine:
- Linux (RHEL, CentOS, Ubuntu, etc.)
- Python 3.8+
- pip3
- sudo access (for systemd service setup)

Verify with:
```bash
python3 --version
pip3 --version
```

## Step 1 — Prepare on a Connected Machine

On a machine with internet access (your DISA workstation):

```bash
git clone https://github.com/damankathuria7/labvault.git
cd labvault
pip download -r requirements.txt -d packages/
```

This downloads all Python dependencies as `.whl` files into the `packages/` folder.

## Step 2 — Transfer to the Lab

Transfer the entire `labvault/` directory (including `packages/`) to the disconnected lab machine using your facility's approved data transfer process.

## Step 3 — Install and Run as a Service

On the lab machine, navigate to the labvault directory and run the setup script:

```bash
cd /path/to/labvault
chmod +x setup_service.sh
sudo ./setup_service.sh
```

This will:
1. Install Python dependencies from the offline `packages/` folder
2. Create a systemd service (`labvault.service`)
3. Enable it to start on boot
4. Start it immediately

## Step 4 — Access LabVault

From any machine on the lab network, open a browser and go to:

```
http://<host-machine-ip>:5050
```

Default login:
- Username: `admin`
- Password: `ChangeMe!2026`

**Change this password immediately.**

## Managing the Service

```bash
# Check if running
sudo systemctl status labvault

# Restart
sudo systemctl restart labvault

# Stop
sudo systemctl stop labvault

# View live logs
sudo journalctl -u labvault -f

# Disable auto-start on boot
sudo systemctl disable labvault
```

## Backup

Back up these two files regularly — they are critical:

- `vault.db` — the database with all credentials
- `.vault_key` — the encryption key for the vault

```bash
cp /path/to/labvault/vault.db /backup/location/vault.db.bak
cp /path/to/labvault/.vault_key /backup/location/.vault_key.bak
```

If `.vault_key` is lost, all encrypted passwords are **unrecoverable**.

## Firewall

If the lab machine has a firewall enabled, open port 5050:

```bash
# firewalld (RHEL/CentOS)
sudo firewall-cmd --permanent --add-port=5050/tcp
sudo firewall-cmd --reload

# ufw (Ubuntu)
sudo ufw allow 5050/tcp
```

## Uninstall

```bash
sudo systemctl stop labvault
sudo systemctl disable labvault
sudo rm /etc/systemd/system/labvault.service
sudo systemctl daemon-reload
```
