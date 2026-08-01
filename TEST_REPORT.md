# Revived V9.9.1 Test Report

Dependency-light validation covers:

- Python AST parsing and compilation
- JavaScript syntax for the widget and embed loader
- Jinja template syntax
- Render YAML and startup-script contracts
- Direct estimate journey and FAQ-first service browsing
- Window Cleaning Services classification and FAQ mapping
- Five Window Cleaning FAQ entries
- Requested Yes-to-more-questions and No-to-contact-form branches
- Button-only welcome menu with no free-text question bar
- 60 approved FAQ answers
- Popup teaser and iframe resize messages
- Revived Service Assistant naming
- Contact-screen state switching
- Professional light palette and full-height contact layout
- Branded contact logo, phone, email, business-hours, and availability components
- Existing SMTP, duplicate-lead, unanswered-question, upload, security, and admin routes
- Static asset references and legacy wording scan

Run the live Flask smoke test after dependencies are installed:

```powershell
python tests/live_request_cycle.py
```

V9.9.1 deployment tests additionally verify:

- Correct public and admin iframe-security headers
- Free and paid Render Blueprint structure
- Python 3.12.4 deployment pin
- Live Flask request-cycle smoke test from the project root
