import os
import tempfile

from flask import Blueprint, render_template, current_app, jsonify
from sqlalchemy import text

from app import db

chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/")
@chat_bp.route("/widget")
def index():
    """Transparent widget host for direct use or automatic iframe embedding."""
    return render_template("index.html", brand=current_app.config["BRAND"])


@chat_bp.route("/demo")
def demo():
    """Backward-compatible local route showing only the floating widget."""
    return render_template("index.html", brand=current_app.config["BRAND"])


@chat_bp.route("/health")
def health():
    return jsonify({"status": "ok", "service": "revived-service-assistant"})


@chat_bp.route("/ready")
def ready():
    checks = {"database": False, "upload_storage": False}
    try:
        db.session.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception:
        db.session.rollback()

    upload_folder = current_app.config["UPLOAD_FOLDER"]
    try:
        os.makedirs(upload_folder, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=upload_folder, prefix="ready-", delete=True) as handle:
            handle.write(b"ok")
            handle.flush()
        checks["upload_storage"] = True
    except OSError:
        checks["upload_storage"] = False

    ready_now = all(checks.values())
    return jsonify({"status": "ready" if ready_now else "not_ready", "checks": checks}), 200 if ready_now else 503


@chat_bp.route("/privacy")
def privacy():
    return render_template("privacy.html")
