"""Idempotent V3 database preparation.

V3 adds admin routes over existing tables, so create_all is sufficient for fresh
installs and harmless for existing V2 databases. Future column changes should
be shipped as Flask-Migrate revisions instead of being added here.
"""
import os
from app import create_app, db

app = create_app(os.environ.get("FLASK_ENV", "development"))

with app.app_context():
    db.create_all()
    print("Revived V3 database preparation complete.")
