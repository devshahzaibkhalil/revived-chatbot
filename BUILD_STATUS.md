# Revived V9.9.1 Build Status

Implemented and source-validated:

- Professional pearl, ivory, and light-grey chatbot background
- Button-only welcome screen with the free-text question composer removed
- Full-height Contact Revived form collecting name, email or phone, and enquiry details
- Single-page contact form with clear fields and a direct submit button
- General contact enquiries saved as leads in the admin dashboard
- Improved message bubbles, buttons, forms, borders, shadows, and hover states
- Direct estimate path retained: choose a service, then collect customer details
- FAQ-first browsing retained for Window Services and Door Services
- Window Cleaning Services card with five approved question-and-answer buttons
- Custom Window Cleaning flow: Yes shows remaining questions; No opens the contact form
- Window Cleaning contact enquiries retain the selected service in the admin dashboard
- Reload-time popup teaser retained
- SMTP owner notifications, unanswered questions, duplicate lead detection, and admin dashboard tools retained
- Direct local widget and WordPress iframe resizing retained

Python syntax, JavaScript syntax, static flow tests, Jinja templates, YAML, assets, and archive integrity are checked before packaging. A live Flask smoke test remains included for environments where dependencies are installed.

Deployment validation added:

- Public widget CSP permits HTTPS WordPress embedding
- Public responses do not send X-Frame-Options
- Admin responses retain X-Frame-Options: DENY and frame-ancestors 'none'
- Free Render Blueprint uses Postgres and no unsupported persistent disk
- Paid Render Blueprint includes persistent upload storage
- PythonAnywhere WSGI auto-detects the account home directory
