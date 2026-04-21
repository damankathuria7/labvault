# LabVault — Offline Password Manager for Disconnected Environments

LabVault is a lightweight, fully offline password manager built for air-gapped and disconnected lab environments (DISA Zone D, SCIFs, classified networks, etc.). It runs as a local web application — one machine hosts it, and everyone on the lab network accesses it through a browser.

No cloud. No internet. No external dependencies at runtime.

## Features

- **AES-256-GCM Encryption** — All stored passwords are encrypted at rest using AES-256-GCM
- **Role-Based Access** — Admin and standard user roles with per-credential sharing and permissions
- **Shared Team Vault** — Store and share credentials across your team with granular access control
- **Password Generator** — Generate strong random passwords with configurable length and complexity
- **Audit Log** — Full audit trail of logins, credential views, edits, shares, and deletions with IP tracking
- **Search & Categories** — Organize credentials by category and search across your vault
- **Session Timeout** — Automatic 15-minute session expiration
- **Zero Network Dependency** — Runs entirely on localhost/LAN with SQLite (no database server needed)

## Requirements

**Host machine (runs LabVault):**
- Python 3.8+
- pip

**All other workstations:**
- A web browser

That's it.

## Quick Start (Connected Environment)

If you have internet access on the machine:

```bash
git clone https://github.com/YOUR_USERNAME/labvault.git
cd labvault
pip install -r requirements.txt
python app.py
```

LabVault will start on `http://0.0.0.0:5050`.

**Default login:** `admin` / `ChangeMe!2026`

> **Change the default password immediately after first login.**

## Offline Deployment (Disconnected / Air-Gapped)

For environments with no internet access, bundle the dependencies ahead of time.

### Step 1 — Package dependencies (on a connected machine)

```bash
git clone https://github.com/YOUR_USERNAME/labvault.git
cd labvault
pip download -r requirements.txt -d packages/
```

This downloads all `.whl` files into a `packages/` folder.

### Step 2 — Transfer to the disconnected environment

Transfer the entire `labvault/` directory (including `packages/`) to the target machine using your facility's approved data transfer process.

### Step 3 — Install and run (on the disconnected machine)

```bash
cd labvault
pip install --no-index --find-links=packages/ -r requirements.txt
python app.py
```

LabVault will start on `http://0.0.0.0:5050`. Any machine on the local network can access it at `http://<host-ip>:5050`.

## Usage

### For Admins
- **Create user accounts** — Admin panel lets you add/remove users and assign roles
- **View audit log** — See who accessed what, when, and from which IP
- **Full vault access** — Admins can view and manage all credentials

### For Users
- **Add credentials** — Store service name, username, password, notes, and category
- **View credentials** — Click to reveal passwords (blurred by default)
- **Share credentials** — Grant other users read or edit access to specific entries
- **Generate passwords** — Use the built-in generator for strong random passwords
- **Search & filter** — Find credentials by service name, username, or category

## Security Notes

- **`.vault_key`** — This file is generated on first run and is used to encrypt/decrypt all vault passwords. **Back it up. If lost, all encrypted passwords are unrecoverable.**
- **`vault.db`** — The SQLite database containing all data. Back up regularly.
- Passwords are encrypted with AES-256-GCM using a 256-bit key
- User account passwords are hashed with bcrypt
- Sessions expire after 15 minutes of inactivity
- All actions are logged to the audit trail

## Project Structure

```
labvault/
├── app.py              # Flask application and routes
├── config.py           # Configuration settings
├── crypto.py           # AES-256-GCM encryption utilities
├── models.py           # SQLite database models and helpers
├── requirements.txt    # Python dependencies
├── static/
│   └── style.css       # UI styling
└── templates/          # HTML templates
    ├── base.html
    ├── login.html
    ├── vault.html
    ├── add_entry.html
    ├── view_entry.html
    ├── edit_entry.html
    ├── generate.html
    ├── share.html
    ├── admin.html
    └── audit.html
```

## Configuration

Edit `config.py` to adjust:
- `SESSION_TIMEOUT` — Session expiration in minutes (default: 15)
- `DEFAULT_PASSWORD_LENGTH` — Default generated password length (default: 20)

## License

MIT
