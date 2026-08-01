"""V8 has no schema changes; keep this marker for deployment sequencing."""
from app import create_app, db

app = create_app()
with app.app_context():
    db.create_all()
    print("V8 estimate-flow upgrade complete.")
