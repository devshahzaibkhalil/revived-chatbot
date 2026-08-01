import os
from app import create_app, db
from app.services.schema_upgrade import ensure_v6_schema

app = create_app(os.environ.get("FLASK_ENV", "development"))

if __name__ == "__main__":
    # Fresh and upgraded local databases are prepared automatically before the
    # browser opens, so an older Revived database cannot break the V6 dashboard.
    with app.app_context():
        db.create_all()
        ensure_v6_schema(db.engine)
    app.run(debug=app.debug, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), use_reloader=False)
