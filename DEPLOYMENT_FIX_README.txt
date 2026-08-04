REVIVED CHATBOT DEPLOYMENT FIX - V9.9.1
(Render-only edition — PythonAnywhere support and its setup files have
been removed from this package.)

WHY THE IFRAME SAID "REFUSED TO CONNECT"
The old package sent a Content-Security-Policy frame-ancestors header that only
allowed revivedwindowsanddoor.com. Any other WordPress origin was blocked.

WHAT WAS FIXED
1. Public chatbot pages now allow HTTPS parent sites by default:
   CHAT_FRAME_ANCESTORS='self' https:
2. Public routes explicitly remove X-Frame-Options.
3. Admin routes remain blocked from iframe embedding.
4. render.yaml now works as a free Render Blueprint using Free Web + Free
   Postgres. The unsupported free persistent disk was removed.
5. render-paid.yaml is included for a paid production service with persistent
   upload storage.
6. Python is consistently pinned to 3.12.4.
7. The uploaded .env and local .venv were removed from this clean package.
8. Email delivery now uses the Mailjet HTTPS API instead of SMTP, so it
   works on Render's free tier (which blocks outbound SMTP ports).

RENDER QUICK SETUP
1. Upload this clean folder to a private GitHub repository.
2. In Render, choose New > Blueprint and connect the repository.
3. Render reads render.yaml and creates a Free web service plus Free Postgres.
4. Enter only ADMIN_PASSWORD when asked. Render generates SECRET_KEY and the app detects its public URL automatically.
5. MAILJET_API_KEY, MAILJET_SECRET_KEY, and MAIL_DEFAULT_SENDER may be left blank for the first test, but no owner-notification emails will send until they're set. See MAILJET_SETUP.txt.
6. Add the resulting onrender.com embed script to WordPress.

IMPORTANT
- Free Render web services sleep after inactivity.
- Free Render Postgres expires after its free trial period.
- Free Render web services do not support persistent disks.
- For long-term production, use render-paid.yaml or configure paid services.
- To restrict embedding later, replace https: with your exact WordPress origins.
