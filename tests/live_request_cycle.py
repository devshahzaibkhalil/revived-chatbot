"""Run a real Flask request-cycle smoke test after dependencies are installed.

Usage from the project root:
    python tests/live_request_cycle.py

The test uses a temporary SQLite database and upload directory. It does not
modify the project's normal development or production database.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

TMP = tempfile.TemporaryDirectory(prefix="revived-live-test-")
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DB_PATH = Path(TMP.name) / "smoke.db"
UPLOAD_PATH = Path(TMP.name) / "uploads"

os.environ.update({
    "FLASK_ENV": "development",
    "DATABASE_URL": f"sqlite:///{DB_PATH}",
    "SECRET_KEY": "live-smoke-test-secret-key-that-is-long-enough",
    "SHOW_DEV_OTP": "0",
    "REMOTE_ZIP_VALIDATION": "0",
    "UPLOAD_FOLDER": str(UPLOAD_PATH),
    "MAILJET_API_KEY": "",
    "MAILJET_SECRET_KEY": "",
    "SMS_WEBHOOK_URL": "",
})

from app import create_app, db  # noqa: E402
from app.models.lead import Lead  # noqa: E402
from app.models.faq_item import FaqItem  # noqa: E402
from app.models.service_area import ServiceArea  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.security import hash_password  # noqa: E402


def assert_status(response, expected=200):
    assert response.status_code == expected, (response.status_code, response.get_data(as_text=True))
    return response.get_json(silent=True)


def main():
    app = create_app("development")
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)

    with app.app_context():
        db.create_all()
        db.session.add(ServiceArea(city="Adairsville", state="GA", service_tier="Primary", is_active=True))
        db.session.add(FaqItem(
            category="Window Repair FAQs",
            question="Can my window be repaired instead of replaced?",
            answer="In many cases, yes. The team will inspect the condition and recommend repair or replacement.",
            display_order=1,
            is_active=True,
        ))
        db.session.add(User(
            name="Content Test User",
            email="content-test@example.com",
            role="content_manager",
            password_hash=hash_password("Content Test Portal 2026!"),
            account_status="active",
        ))
        db.session.commit()

    client = app.test_client()

    # Health and readiness.
    assert assert_status(client.get("/health"))["status"] == "ok"
    ready = assert_status(client.get("/ready"))
    assert ready["status"] == "ready"
    assert all(ready["checks"].values())

    # Direct estimate selection bypasses FAQ questions.
    estimate_start = assert_status(client.post("/api/chat/start", json={}))
    estimate_session = estimate_start["session_id"]
    estimate_menu = assert_status(client.post("/api/chat/message", json={"session_id": estimate_session, "input": "Request a Free Estimate"}))
    assert estimate_menu["step"] == "general_service"
    estimate_contact = assert_status(client.post("/api/chat/message", json={"session_id": estimate_session, "input": "Window Installation or Replacement"}))
    assert estimate_contact["step"] == "collect_name"
    assert estimate_contact["input_type"] == "text"

    # Full FAQ-first customer request.
    payload = assert_status(client.post("/api/chat/start", json={}))
    session_id = payload["session_id"]

    def message(value="", **extra):
        body = {"session_id": session_id, "input": value, **extra}
        return assert_status(client.post("/api/chat/message", json=body))

    assert message("Window Services")["step"] == "window_service"
    faq_menu = message("Window Repair")
    assert faq_menu["step"] == "faq_questions"
    assert "Can my window be repaired instead of replaced?" in faq_menu["options"]
    faq_answer = message("Can my window be repaired instead of replaced?")
    assert faq_answer["step"] == "faq_after_answer"
    assert "interested in moving forward" in faq_answer["prompt"].lower()
    assert message("Yes, Start My Request")["step"] == "collect_name"
    assert message("Jordan Smith")["step"] == "collect_email"
    assert message("jordan@example.com")["step"] == "collect_phone"
    location_step = message("770-555-0184")
    assert location_step["step"] == "collect_location"
    assert "development_code" not in location_step

    location = {"city": "Adairsville", "state": "GA"}
    assert message(location=location)["step"] == "collect_timeline"
    assert message("Within Two to Four Weeks")["step"] == "collect_budget"
    assert message("Need an Estimate")["step"] == "collect_contact_preference"
    contact_preference = {
        "method": "Email",
        "day": "Tuesday",
        "time": "1:00 PM to 3:00 PM",
        "time_zone": "Eastern Time",
    }
    assert message(contact_preference=contact_preference)["step"] == "ask_question"
    assert message("Please confirm whether an inspection is needed.")["step"] == "upload_files"
    assert message("continue")["step"] == "consent"
    review = message(consent={"service": True, "marketing": False})
    assert review["step"] == "review"
    submitted = message("submit")
    assert submitted["step"] == "submit"
    assert submitted["reference_number"].startswith("RWD-")

    with app.app_context():
        lead = Lead.query.filter_by(session_id=session_id).one()
        assert lead.service_area_status == "Primary Service Area"
        assert lead.service_request.service_type == "Window Repair"
        assert lead.project_location.city == "Adairsville"
        assert lead.email_verified is False
        assert lead.project_location.zip_code == ""
        assert lead.project_location.property_type is None
        assert lead.service_request.answers == {}

    # Completed sessions are immutable.
    completed = assert_status(client.post("/api/chat/start", json={"session_id": session_id}))
    assert completed["step"] == "submit"
    assert_status(
        client.post(
            "/api/chat/upload",
            data={"session_id": session_id, "file": (Path(__file__).open("rb"), "late.txt")},
            content_type="multipart/form-data",
        ),
        409,
    )

    # Content-manager login and functional admin modules.
    assert_status(client.get("/admin/login"), 200)
    with client.session_transaction() as flask_session:
        csrf = flask_session["admin_csrf_token"]
    login = client.post(
        "/admin/login",
        data={
            "csrf_token": csrf,
            "email": "content-test@example.com",
            "password": "Content Test Portal 2026!",
            "totp_code": "",
        },
        follow_redirects=False,
    )
    assert login.status_code == 302
    for route in ("/admin/faqs", "/admin/service-areas", "/admin/projects", "/admin/unanswered-questions"):
        response = client.get(route)
        assert response.status_code == 200, (route, response.status_code)

    print("Live Flask request-cycle smoke test passed.")


if __name__ == "__main__":
    try:
        main()
    finally:
        TMP.cleanup()
