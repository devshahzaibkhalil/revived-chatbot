"""Full dependency-light package validation for Revived V8 Estimate Flow."""
from __future__ import annotations

import ast
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import yaml
from jinja2 import Environment

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# Python syntax and AST parsing.
python_files = sorted(path for path in ROOT.rglob("*.py") if "venv" not in path.parts)
for path in python_files:
    source = path.read_text(encoding="utf-8")
    ast.parse(source, filename=str(path))

# JavaScript syntax.
subprocess.run(["node", "--check", str(ROOT / "app/static/js/widget.js")], check=True)
subprocess.run(["node", "--check", str(ROOT / "app/static/js/embed.js")], check=True)
subprocess.run(["node", str(ROOT / "tests/embed_loader_test.js")], cwd=ROOT, check=True)

# Jinja syntax.
env = Environment()
for path in sorted((ROOT / "app/templates").rglob("*.html")):
    env.parse(path.read_text(encoding="utf-8"))

# YAML structure.
render_config = yaml.safe_load((ROOT / "render.yaml").read_text(encoding="utf-8"))
assert isinstance(render_config, dict) and render_config.get("services")
service = render_config["services"][0]
assert service.get("healthCheckPath") == "/ready"
assert service.get("startCommand") == "bash start.sh"
assert service.get("plan") == "free"
assert "disk" not in service, "Free Render services cannot attach a persistent disk"
assert render_config.get("databases"), "Free Render blueprint must include Postgres"
assert render_config["databases"][0].get("plan") == "free"
paid_render_config = yaml.safe_load((ROOT / "render-paid.yaml").read_text(encoding="utf-8"))
paid_service = paid_render_config["services"][0]
assert paid_service.get("disk", {}).get("mountPath") == "/var/data"

# Chat step and dynamic-field contracts.
chat_engine = load_module("build_chat_engine", ROOT / "app/services/chat_engine.py")
assert chat_engine.STEPS["welcome"]["options"] == chat_engine.WELCOME_BUTTONS
for step_name, step in chat_engine.STEPS.items():
    assert step.get("prompt")
    assert step.get("input_type")
for field_set_name in [
    "WINDOW_INSTALL_FIELDS", "WINDOW_REPAIR_FIELDS", "DOOR_INSTALL_FIELDS", "DOOR_REPAIR_FIELDS",
    "GLASS_FIELDS", "SKYLIGHT_FIELDS", "SCREEN_FIELDS", "URGENT_FIELDS", "GENERAL_FIELDS",
]:
    fields = getattr(chat_engine, field_set_name)
    names = [item["name"] for item in fields]
    assert len(names) == len(set(names)), f"Duplicate field in {field_set_name}"
    for item in fields:
        assert item["type"] in {"text", "textarea", "select"}
        if item["type"] == "select":
            assert item.get("options")

# Every template endpoint reference has a corresponding route function or Flask built-in.
route_functions = set()
for route_path in [ROOT / "app/routes/admin.py", ROOT / "app/routes/chat.py", ROOT / "app/routes/api.py"]:
    tree = ast.parse(route_path.read_text(encoding="utf-8"))
    route_functions.update(node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)))
for template in (ROOT / "app/templates").rglob("*.html"):
    text = template.read_text(encoding="utf-8")
    for endpoint in re.findall(r"url_for\(['\"](?:admin|chat|api)\.([A-Za-z0-9_]+)", text):
        assert endpoint in route_functions, f"Unknown endpoint {endpoint} in {template}"

# Public API references in JavaScript are implemented server-side.
api_source = (ROOT / "app/routes/api.py").read_text(encoding="utf-8")
js_source = (ROOT / "app/static/js/widget.js").read_text(encoding="utf-8")
for route in set(re.findall(r"\$\{API_BASE\}(/[^`?]+)", js_source)):
    normalized = route.replace("${encodeURIComponent(value.slice(0, 5))}", "<zip_code>")
    route_pattern = normalized.replace("<zip_code>", "<zip_code>")
    assert route_pattern in api_source or normalized.startswith("/location/zip/"), f"Missing API route for {route}"

# CSS and shell-script sanity.
css = (ROOT / "app/static/css/widget.css").read_text(encoding="utf-8")
assert css.count("{") == css.count("}"), "Unbalanced widget CSS braces"
start_script = (ROOT / "start.sh").read_text(encoding="utf-8")
assert "set -euo pipefail" in start_script and "exec gunicorn" in start_script
assert start_script.index("python upgrade_v7.py") < start_script.index("python upgrade_v8.py") < start_script.index("python upgrade_v9.py") < start_script.index("python seed.py")
requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
assert "Flask==3.1.3" in requirements
assert "Werkzeug==3.1.6" in requirements
assert "blinker==1.9.0" in requirements
seed_source = (ROOT / "seed.py").read_text(encoding="utf-8")
assert 'if os.environ.get("FLASK_ENV") != "production"' in seed_source

# Documentation and deploy essentials.
for required in [
    "README.md", "CHANGELOG.md", "BUILD_STATUS.md", "TEST_REPORT.md", "UPGRADE_INSTRUCTIONS.txt",
    ".env.example", "requirements.txt", "render.yaml", "render-paid.yaml", "start.sh", "upgrade_v3.py",
    "FIRST_TIME_SETUP.bat", "RUN_CHATBOT.bat", "WORDPRESS_EMBED.txt", "FIX_NOTES.txt", "open_demo.py", "upgrade_v6.py", "upgrade_v7.py", "upgrade_v8.py", "upgrade_v9.py",
]:
    assert (ROOT / required).exists(), f"Missing {required}"

# Execute focused flow tests as a separate process to prevent stub-module leakage.
subprocess.run([sys.executable, str(ROOT / "tests/static_flow_tests.py")], cwd=ROOT, check=True)

embed_source = (ROOT / "app/static/js/embed.js").read_text(encoding="utf-8")
assert "revived-widget-ready" in embed_source
assert "revived-parent-ready" in embed_source
assert "revived-chat-frame" in embed_source
assert 'widgetUrl.searchParams.set("teaser_minutes"' in embed_source
chat_routes = (ROOT / "app/routes/chat.py").read_text(encoding="utf-8")
assert '@chat_bp.route("/widget")' in chat_routes
assert '@chat_bp.route("/demo")' in chat_routes
assert 'render_template("index.html"' in chat_routes

faq_catalog = load_module("build_faq_catalog", ROOT / "app/services/faq_catalog.py")
assert sum(len(items) for items in faq_catalog.FAQ_CATALOG.values()) >= 55
assert "rwd-bubble-teaser" in js_source
assert "showTeaser" in js_source
assert "Yes, Start My Request" in api_source
assert "No, Show More Questions" in api_source

assert "rwd-welcome-question" not in js_source
assert "Have another question?" not in js_source
assert "rwd-welcome-question" not in css

assert "Window Cleaning Services" in chat_engine.WINDOW_SERVICES
assert len(faq_catalog.FAQ_CATALOG["Window Cleaning FAQs"]) == 5
assert "Window Cleaning Enquiry" in js_source

print(f"V9.9 build validation passed for {len(python_files)} Python files and all templates/assets.")

# Retained V5 requested simplifications.
assert "rwd-loc-zip" not in js_source
assert "renderWelcomeCarousel" not in js_source
assert "renderPropertyDetails" not in js_source
assert "renderServiceDetails" not in js_source
assert "Development verification code" not in js_source
assert "revived-logo-transparent.png" in js_source
assert "460" in embed_source and "720" in embed_source
assert "property_details" not in chat_engine.STEPS
assert "service_details" not in chat_engine.STEPS

# V8 customer-flow requirements.
assert "Glass, Skylight and Screen" not in chat_engine.WELCOME_BUTTONS
assert 'state["entry_mode"] = "estimate"' in api_source
assert 'if state.get("entry_mode") == "estimate"' in api_source
assert "Specialty Services" not in js_source
assert "Revived Service Assistant" in js_source
assert "rwd-contact-form-card" in js_source and "rwd-contact-form-card" in css
assert "contact_form" in chat_engine.STEPS
assert "contact_request" in api_source
