import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

SECRET_KEY = os.environ.get("PM_SECRET_KEY", secrets.token_hex(32))
DATABASE = os.path.join(BASE_DIR, "vault.db")
VAULT_KEY_FILE = os.path.join(BASE_DIR, ".vault_key")

# Session timeout in minutes
SESSION_TIMEOUT = 15

# Password generation defaults
DEFAULT_PASSWORD_LENGTH = 20
