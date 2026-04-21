"""LabVault — Offline Password Manager for Disconnected Environments."""

import os
import string
import secrets
import time
import functools
from datetime import timedelta

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, jsonify,
)

import config
import models
import crypto

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.permanent_session_lifetime = timedelta(minutes=config.SESSION_TIMEOUT)

# ── Vault key management ─────────────────────────────────────

_vault_key = None


def get_vault_key() -> bytes:
    """Load or generate the vault encryption key."""
    global _vault_key
    if _vault_key:
        return _vault_key
    if os.path.exists(config.VAULT_KEY_FILE):
        with open(config.VAULT_KEY_FILE, "rb") as f:
            _vault_key = f.read()
    else:
        _vault_key = crypto.generate_vault_key()
        with open(config.VAULT_KEY_FILE, "wb") as f:
            f.write(_vault_key)
        os.chmod(config.VAULT_KEY_FILE, 0o600)
    return _vault_key


# ── Auth decorator ────────────────────────────────────────────

def login_required(f):
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("vault"))
        return f(*args, **kwargs)
    return wrapper


# ── Auth routes ───────────────────────────────────────────────

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("vault"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = models.verify_user(username, password)
        if user:
            session.permanent = True
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            models.update_user_login(user["id"])
            models.log_audit(user["id"], username, "login", ip_address=request.remote_addr)
            return redirect(url_for("vault"))
        flash("Invalid credentials.", "danger")
        models.log_audit(None, username or "unknown", "failed_login", ip_address=request.remote_addr)
    return render_template("login.html")


@app.route("/logout")
def logout():
    uid = session.get("user_id")
    uname = session.get("username", "")
    session.clear()
    if uid:
        models.log_audit(uid, uname, "logout", ip_address=request.remote_addr)
    return redirect(url_for("login"))


# ── Vault routes ──────────────────────────────────────────────

@app.route("/vault")
@login_required
def vault():
    search = request.args.get("q", "").strip()
    category = request.args.get("cat", "")
    creds = models.get_credentials_for_user(session["user_id"], session["role"])
    if search:
        creds = [c for c in creds if search.lower() in c["service_name"].lower() or search.lower() in c["username"].lower()]
    if category:
        creds = [c for c in creds if c["category"] == category]
    categories = sorted(set(c["category"] for c in models.get_credentials_for_user(session["user_id"], session["role"])))
    return render_template("vault.html", credentials=creds, search=search, categories=categories, selected_cat=category)


@app.route("/vault/add", methods=["GET", "POST"])
@login_required
def add_entry():
    if request.method == "POST":
        service = request.form.get("service_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        notes = request.form.get("notes", "").strip()
        category = request.form.get("category", "General").strip()
        if not service or not username or not password:
            flash("Service, username, and password are required.", "danger")
            return render_template("add_entry.html")
        key = get_vault_key()
        enc_pw = crypto.encrypt(password, key)
        enc_notes = crypto.encrypt(notes, key) if notes else None
        cred_id = models.add_credential(service, username, enc_pw, enc_notes, category, session["user_id"])
        models.log_audit(session["user_id"], session["username"], "add_credential", target=service, ip_address=request.remote_addr)
        flash("Credential added.", "success")
        return redirect(url_for("vault"))
    return render_template("add_entry.html")


@app.route("/vault/<int:cred_id>")
@login_required
def view_entry(cred_id):
    cred = models.get_credential(cred_id)
    if not cred:
        flash("Not found.", "danger")
        return redirect(url_for("vault"))
    key = get_vault_key()
    password = crypto.decrypt(cred["encrypted_password"], key)
    notes = crypto.decrypt(cred["encrypted_notes"], key) if cred["encrypted_notes"] else ""
    can_edit = models.can_user_edit(session["user_id"], cred_id, session["role"])
    models.log_audit(session["user_id"], session["username"], "view_credential", target=cred["service_name"], ip_address=request.remote_addr)
    return render_template("view_entry.html", cred=cred, password=password, notes=notes, can_edit=can_edit)


@app.route("/vault/<int:cred_id>/edit", methods=["GET", "POST"])
@login_required
def edit_entry(cred_id):
    if not models.can_user_edit(session["user_id"], cred_id, session["role"]):
        flash("No edit permission.", "danger")
        return redirect(url_for("vault"))
    cred = models.get_credential(cred_id)
    if not cred:
        flash("Not found.", "danger")
        return redirect(url_for("vault"))
    key = get_vault_key()
    if request.method == "POST":
        service = request.form.get("service_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        notes = request.form.get("notes", "").strip()
        category = request.form.get("category", "General").strip()
        enc_pw = crypto.encrypt(password, key)
        enc_notes = crypto.encrypt(notes, key) if notes else None
        models.update_credential(cred_id, service, username, enc_pw, enc_notes, category)
        models.log_audit(session["user_id"], session["username"], "edit_credential", target=service, ip_address=request.remote_addr)
        flash("Credential updated.", "success")
        return redirect(url_for("view_entry", cred_id=cred_id))
    password = crypto.decrypt(cred["encrypted_password"], key)
    notes = crypto.decrypt(cred["encrypted_notes"], key) if cred["encrypted_notes"] else ""
    return render_template("edit_entry.html", cred=cred, password=password, notes=notes)


@app.route("/vault/<int:cred_id>/delete", methods=["POST"])
@login_required
def delete_entry(cred_id):
    if not models.can_user_edit(session["user_id"], cred_id, session["role"]):
        flash("No permission.", "danger")
        return redirect(url_for("vault"))
    cred = models.get_credential(cred_id)
    if cred:
        models.delete_credential(cred_id)
        models.log_audit(session["user_id"], session["username"], "delete_credential", target=cred["service_name"], ip_address=request.remote_addr)
        flash("Credential deleted.", "success")
    return redirect(url_for("vault"))


# ── Password generator ────────────────────────────────────────

@app.route("/generate", methods=["GET", "POST"])
@login_required
def generate_password():
    generated = None
    length = config.DEFAULT_PASSWORD_LENGTH
    use_upper = True
    use_lower = True
    use_digits = True
    use_special = True

    if request.method == "POST":
        length = int(request.form.get("length", 20))
        length = max(8, min(128, length))
        use_upper = "uppercase" in request.form
        use_lower = "lowercase" in request.form
        use_digits = "digits" in request.form
        use_special = "special" in request.form

        charset = ""
        if use_upper:
            charset += string.ascii_uppercase
        if use_lower:
            charset += string.ascii_lowercase
        if use_digits:
            charset += string.digits
        if use_special:
            charset += "!@#$%^&*()-_=+[]{}|;:,.<>?"
        if not charset:
            charset = string.ascii_letters + string.digits
        generated = "".join(secrets.choice(charset) for _ in range(length))

    return render_template(
        "generate.html",
        generated=generated,
        length=length,
        use_upper=use_upper,
        use_lower=use_lower,
        use_digits=use_digits,
        use_special=use_special,
    )


# ── Admin routes ──────────────────────────────────────────────

@app.route("/admin")
@admin_required
def admin_panel():
    users = models.list_users()
    return render_template("admin.html", users=users)


@app.route("/admin/add_user", methods=["POST"])
@admin_required
def admin_add_user():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "user")
    if not username or not password:
        flash("Username and password required.", "danger")
        return redirect(url_for("admin_panel"))
    try:
        models.create_user(username, password, role)
        models.log_audit(session["user_id"], session["username"], "create_user", target=username, ip_address=request.remote_addr)
        flash(f"User '{username}' created.", "success")
    except Exception:
        flash("Username already exists.", "danger")
    return redirect(url_for("admin_panel"))


@app.route("/admin/delete_user/<int:user_id>", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    if user_id == session["user_id"]:
        flash("Cannot delete yourself.", "danger")
        return redirect(url_for("admin_panel"))
    user = models.get_user(user_id)
    if user:
        models.delete_user(user_id)
        models.log_audit(session["user_id"], session["username"], "delete_user", target=user["username"], ip_address=request.remote_addr)
        flash("User deleted.", "success")
    return redirect(url_for("admin_panel"))


@app.route("/admin/audit")
@admin_required
def audit_log():
    logs = models.get_audit_log()
    return render_template("audit.html", logs=logs)


# ── Share / access management ────────────────────────────────

@app.route("/vault/<int:cred_id>/share", methods=["GET", "POST"])
@login_required
def share_entry(cred_id):
    if not models.can_user_edit(session["user_id"], cred_id, session["role"]):
        flash("No permission.", "danger")
        return redirect(url_for("vault"))
    cred = models.get_credential(cred_id)
    if not cred:
        flash("Not found.", "danger")
        return redirect(url_for("vault"))
    if request.method == "POST":
        target_user = request.form.get("user_id")
        can_edit = 1 if "can_edit" in request.form else 0
        if target_user:
            models.grant_access(cred_id, int(target_user), can_edit)
            models.log_audit(session["user_id"], session["username"], "share_credential", target=cred["service_name"], ip_address=request.remote_addr)
            flash("Access granted.", "success")
    users = models.list_users()
    return render_template("share.html", cred=cred, users=users)


# ── App startup ───────────────────────────────────────────────

def setup():
    """Initialize DB and create default admin if needed."""
    models.init_db()
    get_vault_key()
    # Create default admin if no users exist
    if not models.list_users():
        models.create_user("admin", "ChangeMe!2026", "admin")
        print("[*] Default admin created — username: admin / password: ChangeMe!2026")
        print("[!] CHANGE THIS PASSWORD IMMEDIATELY after first login.")


with app.app_context():
    setup()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=False)
