#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
mkdir -p .local
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if ! .venv/bin/python -c 'import django, psycopg, numpy' 2>/dev/null; then
    .venv/bin/python -m pip install -r requirements.txt
fi
if [ ! -s .local/secret ]; then
    .venv/bin/python -c 'import secrets;print(secrets.token_urlsafe(64))' > .local/secret
fi
export DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:-$(cat .local/secret)}"
export PGHOST="${PGHOST:-127.0.0.1}" PGPORT="${PGPORT:-5433}"
export PGUSER="${PGUSER:-lighting}" PGDATABASE="${PGDATABASE:-lighting}"
if [ "$#" -gt 0 ]; then
    exec .venv/bin/python app/manage.py "$@"
fi
exec .venv/bin/python app/manage.py runserver 127.0.0.1:8000 --insecure --noreload
