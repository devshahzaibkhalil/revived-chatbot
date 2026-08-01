"""Create V2 tables that are safe to add to an existing Revived database.

This script does not delete or rewrite customer records. Back up the database
before any production schema change. A formal Flask-Migrate migration remains
the recommended production approach.
"""
import os

from app import create_app, db

app = create_app(os.environ.get("FLASK_ENV", "development"))

with app.app_context():
    db.create_all()
    print("Revived V2 additive tables are available.")
