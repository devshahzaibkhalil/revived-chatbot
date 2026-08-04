# Revived Windows and Doors Service Assistant V9.9.1

## V9.9.1 deployment fix

- Fixed WordPress iframe refusal by allowing HTTPS parent sites on public widget routes.
- Kept admin pages protected from framing.
- Added a free Render Blueprint with Postgres and a separate paid Blueprint with persistent uploads.
- Removed deployment secrets and the local virtual environment from the clean ZIP.


## V9.9 Window Cleaning Services

- Added a **Window Cleaning Services** button inside Window Services.
- Added five approved window-cleaning FAQ buttons and answers.
- After each answer, the chatbot asks whether the visitor is interested in moving forward.
- In this custom flow, **Yes** displays the remaining questions and **No** opens the short name, email or phone, and details form.
- The submitted lead is stored as a Window Cleaning Services enquiry.

## V9.8 button-only welcome screen

- Removed the “Have another question?” text composer from the welcome screen.
- The welcome screen now shows only the service and navigation buttons.
- Contact Revived still opens the direct name, email or phone, and message form.
- The floating launcher and 15-minute reload invitation remain enabled.

## V9 professional design refresh

- The chat workspace now uses a soft pearl, ivory, and light-grey professional background.
- Contact Revived opens a compact lead form asking for the visitor’s name, email or phone, and a short message. It submits directly to the admin dashboard without forcing the full estimate flow.
- Buttons, forms, message bubbles, borders, and shadows were refined while retaining the V8 estimate and FAQ behaviour.

## V8 estimate and service navigation

- The Specialty Services welcome card has been removed.
- Request a Free Estimate opens the service list and then goes directly to name, email, phone, location, callback, uploads, consent, and review.
- Window Services and Door Services remain FAQ-first journeys.
- The customer-facing name is Revived Service Assistant.
- The header and contact form have been refined for a clearer, faster enquiry experience.

A Flask chatbot and admin lead-management system for Revived Windows and Doors LLC.

## Retained V7 FAQ additions

- Reload-time pop bubble appears every time the widget page loads
- Service-specific FAQ journey after a visitor selects Window Repair, Window Replacement, Door, Glass, Screen, Skylight, or another mapped service
- 60 approved FAQ answers seeded into the admin-manageable knowledge base
- Every FAQ question is displayed as a clickable button
- After every answer, the bot asks whether the visitor wants to move forward
- **Yes, Start My Request** begins the name, email, phone, city/state, timing, callback, upload, consent, and submission flow
- **No, Show More Questions** displays remaining questions in that service category
- Pricing and warranty question groups are available from every service FAQ screen
- Custom unanswered questions are saved, emailed to the owner when Mailjet is configured, and shown in Admin → Unanswered Questions
- Existing V6 email notifications (now via Mailjet), duplicate lead detection, dashboard alerts, email logs, and admin controls remain included

## Run in VS Code on Windows

1. Extract the ZIP into a new folder.
2. Open that folder in VS Code.
3. Open **Terminal → New Terminal**.
4. Run:

```powershell
.\FIRST_TIME_SETUP.bat
```

5. Start the app:

```powershell
.\RUN_CHATBOT.bat
```

Open:

```text
Chatbot: http://127.0.0.1:5000/
Admin:   http://127.0.0.1:5000/admin/login
```

The first-time setup imports all approved FAQ questions and answers. For an existing database, run:

```powershell
python upgrade_v7.py
python upgrade_v8.py
python upgrade_v9.py
python seed_faq.py
```

## Customer FAQ flow

```text
Choose Window Services
→ Choose Window Repair
→ Choose a FAQ question button
→ Read the approved answer
→ Are you interested in moving forward?
   Yes → Start the service-request form
   No  → Show remaining FAQ questions
```

General business questions are available through **Contact Revived → General Business Questions**. Pricing and warranty questions appear inside every service FAQ section.

## Mailjet owner email setup

Open `.env` and configure Mailjet (used instead of SMTP so email works on hosts like Render that block outbound SMTP ports):

```env
OWNER_EMAIL=revivedwd@gmail.com
PUBLIC_BASE_URL=http://127.0.0.1:5000
MAILJET_API_KEY=your_real_api_key
MAILJET_SECRET_KEY=your_real_secret_key
MAIL_SENDER_NAME=Revived Windows and Doors
MAIL_DEFAULT_SENDER=revivedwd@gmail.com
```

Get API keys at https://app.mailjet.com/account/apikeys and verify `MAIL_DEFAULT_SENDER` as a sender address at https://app.mailjet.com/account/sender. See `MAILJET_SETUP.txt` for the full walkthrough. Restart the server and test from:

```text
http://127.0.0.1:5000/admin/email-notifications
```

## WordPress embed

```html
<script src="https://YOUR-APP-DOMAIN/static/js/embed.js?v=9.9.1" defer></script>
```

The loader expands for the reload-time teaser and the full chat window automatically. Do not use a manually sized iframe.

## Production essentials

Set secure production secrets, PostgreSQL, Mailjet, approved iframe domains, MFA, persistent uploads, backups, and malware scanning before launch.
