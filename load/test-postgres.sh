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

# Exercise real dump/restore tools only inside the disposable test container.
if [ "${1:-}" = "--load" ]; then exit 0; fi
"$python" manage.py migrate --noinput --verbosity 0
"$python" manage.py shell --verbosity 0 <<'PY'
from datetime import timedelta
from django.utils import timezone
from league.models import Tournament
from league.services import save_squad

for game, size in (("bgmi", 5), ("free-fire", 4), ("real-cricket", 1)):
    now = timezone.now()
    event = Tournament.objects.create(
        game=game, mode="solo" if size == 1 else "squad", name="Restore " + game,
        open=True, slots=10, starts=now + timedelta(days=1), ends=now + timedelta(days=2),
    )
    roster = [
        dict(name=f"Demo{i}", uid=str(910000+i), phone="9000000000",
             full_name=f"Test Player {i}", email=f"demo{i}@example.org")
        for i in range(size)
    ]
    save_squad(event.pk, "Synthetic", roster, game=game)
PY
docker exec -i "$container" sh -eu <<'SH'
pg_dump -U postgres -Fc -f /tmp/rehearsal.dump tekron_test_source
createdb -U postgres tekron_restored
pg_restore -U postgres --exit-on-error --single-transaction -d tekron_restored /tmp/rehearsal.dump
for db in tekron_test_source tekron_restored; do
    for table in league_tournament league_registration league_player; do
        psql -X -U postgres -d "$db" -v ON_ERROR_STOP=1 -c "COPY (SELECT * FROM $table ORDER BY id) TO STDOUT CSV" > "/tmp/$db.$table"
    done
done
for table in league_tournament league_registration league_player; do
    cmp "/tmp/tekron_test_source.$table" "/tmp/tekron_restored.$table"
done
test "$(psql -X -U postgres -d tekron_restored -Atc 'SELECT count(*) FROM league_player')" = 10
echo "Recovery drill passed for 3 entries and 10 players."
SH
