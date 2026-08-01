REVIVED CHATBOT DEPLOYMENT FIX - V9.9.1

WHY THE IFRAME SAID "REFUSED TO CONNECT"
The old package sent a Content-Security-Policy frame-ancestors header that only
allowed revivedwindowsanddoor.com. Any other WordPress origin was blocked.

WHAT WAS FIXED
1. Public chatbot pages now allow HTTPS parent sites by default:
   CHAT_FRAME_ANCESTORS='self' https:
2. Public routes explicitly remove X-Frame-Options.
3. Admin routes remain blocked from iframe embedding.
4. PythonAnywhere WSGI setup no longer requires editing the username when the
   project is stored in ~/revived-chatbot.
5. render.yaml now works as a free Render Blueprint using Free Web + Free
   Postgres. The unsupported free persistent disk was removed.
6. render-paid.yaml is included for a paid production service with persistent
   upload storage.
7. Python is consistently pinned to 3.12.4.
8. The uploaded .env and local .venv were removed from this clean package.

PYTHONANYWHERE QUICK SETUP
1. Extract this folder to /home/YOURUSERNAME/revived-chatbot
2. Create and activate a Python 3.12 virtualenv.
3. Run: pip install -r requirements.txt
4. Run: cp .env.pythonanywhere.example .env
5. Edit .env and set SECRET_KEY, ADMIN_PASSWORD, PUBLIC_BASE_URL and email values.
6. Copy pythonanywhere_wsgi.py into the Web-tab WSGI file.
7. Set the virtualenv and static mapping, then Reload.
8. Embed with:
   <script src="https://YOURUSERNAME.pythonanywhere.com/static/js/embed.js?v=9.9.1" defer></script>

RENDER QUICK SETUP
1. Upload this clean folder to a private GitHub repository.
2. In Render, choose New > Blueprint and connect the repository.
3. Render reads render.yaml and creates a Free web service plus Free Postgres.
4. Enter only ADMIN_PASSWORD when asked. Render generates SECRET_KEY and the app detects its public URL automatically.
5. SMTP fields may be left blank for the first test.
6. Add the resulting onrender.com embed script to WordPress.

IMPORTANT
- Free Render web services sleep after inactivity.
- Free Render Postgres expires after its free trial period.
- Free Render web services do not support persistent disks or SMTP ports.
- For long-term production, use render-paid.yaml or configure paid services.
- To restrict embedding later, replace https: with your exact WordPress origins.
