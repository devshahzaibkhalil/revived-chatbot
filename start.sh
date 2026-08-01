#!/usr/bin/env bash
set -euo pipefail
python upgrade_v7.py
python upgrade_v8.py
python upgrade_v9.py
python seed.py
python seed_faq.py
exec gunicorn --workers "${WEB_CONCURRENCY:-1}" --threads "${GUNICORN_THREADS:-4}" --timeout "${GUNICORN_TIMEOUT:-60}" --bind "0.0.0.0:${PORT:-10000}" run:app
