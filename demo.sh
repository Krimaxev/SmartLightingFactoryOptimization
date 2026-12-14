#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt
if [ ! -d app/demo/node_modules/@electric-sql/pglite-socket ]; then
    npm ci --prefix app/demo --ignore-scripts --no-audit --no-fund
fi
exec node app/demo/start.mjs
