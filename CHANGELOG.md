# V9.9.1 - Deployment and iframe fix

- Public widget responses now support HTTPS WordPress embedding by default.
- Public routes remove X-Frame-Options while admin routes remain non-embeddable.
- Added a free Render Blueprint backed by Postgres and a paid production Blueprint.
- Simplified PythonAnywhere WSGI configuration and standardized Python 3.12.4.
- Removed local secrets, caches, and virtual environments from the distributable package.

# Changelog

## V9.9

- Added Window Cleaning Services to the Window Services grid.
- Added five approved window-cleaning FAQs.
- Added the requested custom decision flow: Yes shows remaining questions; No opens the contact form.
- Window-cleaning contact submissions retain the selected service in the admin lead record.

# V9.8 - Button-Only Welcome Screen

- Removed the “Have another question?” text input and send button from the welcome screen.
- Kept every welcome navigation and service button unchanged.
- Retained the Contact Revived lead form and the 15-minute reload invitation bubble.

# V9.7 - 15-Minute Bubble Invitation

- Shows the clickable teaser after every page load/reload.
- Keeps the teaser visible for 15 minutes by default.
- Adds configurable `data-teaser-minutes` and `data-teaser-delay` embed options.
- Adds a subtle launcher attention ring while the teaser is visible.

# V9.6 Contact Form Update

- Replaced the Contact Revived phone/email/hours page with a direct contact form.
- The form collects full name, email or phone, enquiry details, and contact consent.
- Contact submissions are saved as General Contact Request leads and emailed to the owner when SMTP is configured.
- Added a contact-specific confirmation screen after submission.

# V9.2 Exact Widget Dimensions

- Desktop floating bubble: 80 × 80 px
- Desktop launcher logo: 54 px wide and no more than 38 px high
- Desktop chatbot: maximum 460 × 720 px
- Mobile floating bubble: 76 × 76 px
- Mobile chatbot: full viewport width and height
- Embed iframe closed size updated to prevent launcher clipping
- Widget cache version updated to 9.2.0

# V9.1 Launcher Size Update

- Increased the desktop launcher to 76 × 76 pixels.
- Increased the mobile launcher to 68 × 68 pixels.
- Enlarged the logo inside the launcher proportionally.
- Expanded the closed WordPress iframe so the launcher shadow is not clipped.
- Adjusted the reload invitation position to match the larger launcher.

# V9 Design Refresh

- Added a professional pearl, ivory, and soft-grey chat background.
- Redesigned the contact screen to use the full chat area without an empty conversation gap.
- Added a branded contact header, prominent logo, contact icons, larger details, and a service-hours note.
- Refined cards, buttons, message bubbles, forms, borders, shadows, and hover states.

# V8 Changes

- Removed the Specialty Services card from the welcome menu.
- Added an estimate entry-mode flag so estimate service selections bypass FAQ questions and begin contact collection immediately.
- Kept service browsing FAQ-first for Window Services and Door Services.
- Renamed the customer interface to Revived Service Assistant.
- Darkened the header, added a gold divider, enlarged the logo, and enlarged phone, email, and business-hours details.

# V7 Service FAQ Flow

- Added a pop bubble that appears on every page reload
- Imported 51 supplied FAQ answers plus 4 retained skylight answers
- Mapped every public service button to an FAQ category
- Added question buttons, answer display, move-forward prompt, remaining-question flow, pricing questions, warranty questions, and custom unanswered-question capture
- Preserved V6 SMTP, duplicate lead, admin alert, and email-log functionality
- Added teaser-aware WordPress iframe resizing
- Added V7 upgrade and validation coverage

# Changelog

## V6 Admin Alerts and SMTP

- Added owner SMTP notifications for new leads.
- Added immediate owner notification for unanswered customer questions.
- Added customer confirmation email logging.
- Added SMTP test form and email delivery-history page.
- Added failed-email dashboard alerts.
- Added automatic recent-contact duplicate detection.
- Added duplicate lead status: Unique, Flagged, Confirmed, and Cleared.
- Added duplicate review filters and matched-lead links.
- Added recent leads, questions, and email errors to the dashboard.
- Added automatic V6 schema compatibility for existing SQLite/PostgreSQL databases.
- Added a compact typed-question field while keeping the FAQ menu card removed.
- Retained the clean Revived logo/header and simplified city/state flow.
