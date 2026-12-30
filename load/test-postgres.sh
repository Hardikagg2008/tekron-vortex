#!/bin/sh
# Run from the repo root with Docker Desktop running. Never use an existing DB.
set -eu
python=${PYTHON:-.venv/bin/python}
"$python" -c 'import django, psycopg'
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
container=$(docker run --rm -d --publish 127.0.0.1::5432 \
    -e POSTGRES_PASSWORD -e POSTGRES_DB=tekron_test_source postgres:17)
trap 'docker rm -f "$container" >/dev/null 2>&1 || true' EXIT
trap 'exit 1' INT TERM
port=$(docker port "$container" 5432/tcp)
case "$port" in
    127.0.0.1:*) ;;
    *) echo "Expected a loopback-only database" >&2; exit 1 ;;
esac
tries=0
until docker exec "$container" pg_isready -q -h 127.0.0.1 -U postgres -d tekron_test_source; do
    tries=$((tries + 1))
    if [ "$tries" -ge 45 ]; then echo "PostgreSQL startup timed out" >&2; exit 1; fi
    sleep 1
done
export DATABASE_URL="postgresql://postgres:${POSTGRES_PASSWORD}@${port}/tekron_test_source"
export TURNSTILE_SITE_KEY="" TURNSTILE_SECRET_KEY=""
export DEBUG=1 VERCEL=1 EMAIL_ENABLED=0 SHEET_ID='' REDIS_URL='' ADMIN_ALLOWED_IPS=''
export ALLOWED_HOSTS=testserver,localhost,127.0.0.1 LOAD_TEST_RATE_MULTIPLIER=1
if [ "${1:-}" = "--load" ]; then
    "$python" manage.py test load.registration league.tests.ConcurrentSlotsTest --noinput
else
    "$python" manage.py test --noinput --verbosity 2
fi
