"""WSGI entry point for PythonAnywhere.

Copy this file's contents into the WSGI configuration file shown on the
PythonAnywhere Web tab. The default project folder is ~/revived-chatbot.
Set REVIVED_PROJECT_HOME before import only if you use a different folder.
"""
import os
import sys
from pathlib import Path

PROJECT_HOME = Path(
    os.environ.get("REVIVED_PROJECT_HOME", str(Path.home() / "revived-chatbot"))
).expanduser().resolve()

if not PROJECT_HOME.exists():
    raise RuntimeError(
        f"Revived project folder was not found at {PROJECT_HOME}. "
        "Move the project to ~/revived-chatbot or set REVIVED_PROJECT_HOME."
    )

if str(PROJECT_HOME) not in sys.path:
    sys.path.insert(0, str(PROJECT_HOME))

os.chdir(PROJECT_HOME)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(PROJECT_HOME / ".env", override=True)
os.environ.setdefault("FLASK_ENV", "production")

from app import create_app  # noqa: E402

application = create_app(os.environ.get("FLASK_ENV", "production"))
