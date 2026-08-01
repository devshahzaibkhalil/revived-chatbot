"""Dependency-light validation for the Revived V8 estimate flow package."""
from __future__ import annotations

import importlib.util
import re
import sys
import types
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module



faq_catalog = load_module("rwd_faq_catalog", ROOT / "app/services/faq_catalog.py")
assert sum(len(items) for items in faq_catalog.FAQ_CATALOG.values()) >= 55
assert len(faq_catalog.FAQ_CATALOG["Window Repair FAQs"]) == 9
assert len(faq_catalog.FAQ_CATALOG["Window Replacement FAQs"]) == 8
assert len(faq_catalog.FAQ_CATALOG["Door Repair and Replacement FAQs"]) == 7
assert len(faq_catalog.FAQ_CATALOG["Glass Replacement FAQs"]) == 7
assert len(faq_catalog.FAQ_CATALOG["Window Screen FAQs"]) == 5
assert len(faq_catalog.FAQ_CATALOG["Window Cleaning FAQs"]) == 5

chat_engine = load_module("rwd_chat_engine", ROOT / "app/services/chat_engine.py")
rules = load_module("rwd_business_rules", ROOT / "app/services/business_rules.py")

# Every public service label must classify to a real field set.
all_services = set(chat_engine.GENERAL_SERVICES + chat_engine.WINDOW_SERVICES + chat_engine.DOOR_SERVICES + chat_engine.SPECIALTY_SERVICES)
for label in all_services:
    result = chat_engine.classify_service(label)
    assert result["lead_type"]
    assert result["request_type"]
    assert result["fields"]
    assert any(field["name"] == "issue_description" for field in result["fields"])
    assert chat_engine.faq_category_for_service(label), f"No FAQ category mapped for {label}"

assert chat_engine.classify_service("Window Repair")["lead_type"] == "window_repair"
assert chat_engine.classify_service("Exterior Door Replacement")["lead_type"] == "door_replacement"
assert chat_engine.classify_service("Urgent Board-Up or Security Issue")["lead_type"] == "window_boardup"
assert chat_engine.classify_service("Window Screen Repair")["lead_type"] == "screen_repair"
assert chat_engine.classify_service("Window Cleaning Services")["lead_type"] == "window_cleaning"
assert chat_engine.classify_service("Other Home Improvement Enquiry")["lead_type"] == "human_review"

# Pure lead rules.
assert rules.service_area_status({"city": "Adairsville", "state": "GA"}) == "Primary Service Area"
assert rules.service_area_status({"city": "Alpharetta", "state": "GA"}) == "Extended Service Area"
assert rules.service_area_status({"city": "Savannah", "state": "GA"}) == "Service Area Review Required"
assert rules.service_area_status({"city": "Chattanooga", "state": "TN"}) == "Outside Current Service Area"
assert rules.priority_from_state({"lead_type": "window_boardup"}) == "Urgent"
assert rules.priority_from_state({"service_details": {"opening_secure": False}}) == "Urgent"
assert rules.priority_from_state({"service_details": {"visible_rot": True}}) == "High"
assert rules.priority_from_state({"timeline": "Just Researching"}) == "Low"
valid_submission = {
    "service_type": "Window Repair", "full_name": "Jordan Smith", "email": "jordan@example.com",
    "phone": "+17705550184", "city": "Adairsville", "state": "GA",
    "timeline": "Within Two to Four Weeks", "consent_service": True,
}
assert not rules.submission_validation_errors(valid_submission)
assert rules.submission_validation_errors({})

# Stub Flask current_app so validators run without Flask.
class ConfigProxy:
    config = {"REMOTE_ZIP_VALIDATION": False, "ZIP_VALIDATION_TIMEOUT": 0.1}


sys.modules["flask"] = types.SimpleNamespace(current_app=ConfigProxy())
validators = load_module("rwd_validators", ROOT / "app/services/validators.py")
assert validators.validate_name("Jordan Smith").valid
assert not validators.validate_name("test").valid
assert validators.validate_email("jordan@example.com").valid
assert validators.validate_us_phone("770-555-0184").valid
assert validators.validate_location("Adairsville", "GA").valid
assert not validators.validate_location("USA", "GA").valid
assert validators.validate_contact_preference("Tuesday", "1:00 PM to 3:00 PM", "Eastern Time").valid
assert not validators.validate_contact_preference("Tuesday", "1:00 PM to 3:00 PM", "Europe/London").valid

# Upload validation checks real signatures and ZIP-based Office structures.
file_security = load_module("rwd_file_security", ROOT / "app/services/file_security.py")
allowed = {"png", "webp", "docx", "xlsx", "txt"}
assert file_security.validate_upload("photo.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, allowed, 1024).valid
assert not file_security.validate_upload("fake.webp", b"RIFF" + b"0" * 40, allowed, 1024).valid
assert file_security.validate_upload("photo.webp", b"RIFF\x24\x00\x00\x00WEBP" + b"0" * 24, allowed, 1024).valid
buf = BytesIO()
with zipfile.ZipFile(buf, "w") as archive:
    archive.writestr("[Content_Types].xml", "<Types />")
    archive.writestr("word/document.xml", "<document />")
assert file_security.validate_upload("scope.docx", buf.getvalue(), allowed, 1024 * 1024).valid
assert not file_security.validate_upload("scope.xlsx", buf.getvalue(), allowed, 1024 * 1024).valid

api_source = (ROOT / "app/routes/api.py").read_text()
for route in ["/public/services", "/chat/start", "/chat/message", "/chat/upload", "/chat/link", "/chat/new"]:
    assert route in api_source
assert 'if convo.status == "completed"' in api_source
assert "continue_unverified" in api_source
assert "resend_code" in api_source
assert "development_code" not in (ROOT / "app/static/js/widget.js").read_text()
assert "_service_area_status(state)" in api_source
assert "CLAMSCAN_PATH" in api_source

admin_source = (ROOT / "app/routes/admin.py").read_text()
for function_name in [
    "conversations_list", "faqs_list", "faq_create", "faq_edit", "unanswered_questions_list",
    "service_areas_list", "service_area_create", "service_area_edit", "projects_list",
    "project_create", "project_edit", "scan_file", "update_lead", "add_lead_note",
    "email_notifications", "test_email_notification", "review_duplicate_lead", "resend_owner_email",
]:
    assert f"def {function_name}" in admin_source
assert "consume_recovery_code" not in admin_source

chat_source = (ROOT / "app/routes/chat.py").read_text()
assert '@chat_bp.route("/health")' in chat_source
assert '@chat_bp.route("/ready")' in chat_source
assert '@chat_bp.route("/widget")' in chat_source
assert '@chat_bp.route("/demo")' in chat_source
assert 'render_template("index.html"' in chat_source

config_source = (ROOT / "config.py").read_text()
assert "validate_runtime_config" in config_source
assert "SHOW_DEV_OTP = False" in config_source
assert "UPLOAD_FOLDER = os.environ.get" in config_source

# Verify hard-coded static asset paths exist.
asset_refs = set()
for path in list((ROOT / "app").rglob("*.py")) + list((ROOT / "app").rglob("*.js")) + list((ROOT / "app").rglob("*.html")):
    text = path.read_text(errors="ignore")
    asset_refs.update(re.findall(r"/static/(?:img|css|js)/[A-Za-z0-9_./-]+", text))
missing = []
for ref in sorted(asset_refs):
    relative = ref.removeprefix("/static/")
    if not (ROOT / "app/static" / relative).exists():
        missing.append(ref)
assert not missing, f"Missing static assets: {missing}"

# Old-business content must not survive in user-facing source or documentation.
legacy_patterns = ["James " + "Wholesale Homes", "Sell " + "a Property", "Buyer " + "Criteria", "Funding " + "Deal"]
scan_files = [*ROOT.glob("*.md"), *ROOT.glob("*.txt"), *(ROOT / "app").rglob("*.html"), *(ROOT / "app").rglob("*.js")]
for path in scan_files:
    text = path.read_text(errors="ignore")
    for pattern in legacy_patterns:
        assert pattern not in text, f"Legacy wording {pattern!r} found in {path}"

widget_source = (ROOT / "app/static/js/widget.js").read_text()
embed_source = (ROOT / "app/static/js/embed.js").read_text()
assert "revived-parent-ready" in widget_source
assert "revived-widget-ready" in widget_source
assert "parentReady" in widget_source
assert "renderWelcomeCarousel" not in widget_source
assert "rwd-loc-zip" not in widget_source
assert "renderPropertyDetails" not in widget_source
assert "renderServiceDetails" not in widget_source
assert "revived-logo-transparent.png" in widget_source
assert "window.open(" not in widget_source
assert 'storage.set(OPEN_KEY, "0")' in widget_source
assert 'win.classList.add("open")' in widget_source
assert 'bubble.addEventListener("click", openChat)' in widget_source
assert "window.sessionStorage" in widget_source
assert "revived-chat-frame" in embed_source
assert "applySize" in embed_source
assert 'widgetUrl.searchParams.set("embed", "1")' in embed_source
assert "rwd-bubble-teaser" in widget_source
assert "showTeaser" in widget_source
assert "teaserVisible" in embed_source
assert "Yes, Start My Request" in api_source
assert "No, Show More Questions" in api_source
assert "Pricing and Estimate Questions" in api_source

assert "send_unanswered_question_notification" in api_source
assert "_find_duplicate_candidate" in api_source
assert "duplicate_status" in (ROOT / "app/models/lead.py").read_text()
assert "smtp_configuration_summary" in (ROOT / "app/services/notifications.py").read_text()
assert "Email Notifications" in (ROOT / "app/templates/admin/dashboard.html").read_text()
assert "Duplicate Review" in (ROOT / "app/templates/admin/dashboard.html").read_text()

assert "rwd-welcome-question" not in widget_source
assert "Have another question?" not in widget_source

assert "Window Cleaning Services" in chat_engine.WINDOW_SERVICES
assert 'state["faq_flow"] = "window_cleaning"' in api_source
assert "Are you interested in moving forward with this service?" in api_source
assert '["Yes", "No", "Back to Services"]' in api_source
assert "Window Cleaning Enquiry" in widget_source

print("Revived V9.9 window-cleaning flow static tests passed.")

assert "Glass, Skylight and Screen" not in chat_engine.WELCOME_BUTTONS
assert 'state["entry_mode"] = "estimate"' in api_source
assert 'if state.get("entry_mode") == "estimate"' in api_source
assert "Specialty Services" not in widget_source
assert "Service Assistant" in widget_source
