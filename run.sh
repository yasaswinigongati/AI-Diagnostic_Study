#!/usr/bin/env bash
# One command to run everything:  ./run.sh
# Creates the venv, installs deps, builds the frontend, seeds the demo account and starts the server.
set -e
cd "$(dirname "$0")"

[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt

if [ ! -d frontend/dist ]; then
  (cd frontend && npm install --no-audit --no-fund && npm run build)
fi

[ -f .env ] || cp .env.example .env
python -W ignore -m backend.seed_demo

echo
echo "GapFinder AI is running at http://localhost:8000"
echo "Demo login: student@demo.com / demo123"
exec uvicorn backend.main:app --host 0.0.0.0 --port 8000
