"""Idempotent V6 database upgrade for SMTP logs and duplicate lead review."""
import os

from app import create_app, db
from app.services.schema_upgrade import ensure_v6_schema

app = create_app(os.environ.get("FLASK_ENV", "development"))

with app.app_context():
    db.create_all()
    ensure_v6_schema(db.engine)
    print("Revived V6 database upgrade complete.")
