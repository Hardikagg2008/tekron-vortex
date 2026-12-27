# Tekron Vortex Esports

Django tournament platform with PostgreSQL, Redis, Celery, a durable database job outbox and server-rendered pages. All event content is managed in the organizer console. The supplied landscape and supply crate are original vector artwork. Replace them with properly licensed battlefield photography or artwork for a photorealistic campaign.

## Temporary registration without email

`EMAIL_ENABLED=0` is the default. Players sign up with an email and password and continue directly to registration. The address remains unverified. Share invitation links privately because the link and matching UID are the proof of access. Email confirmation, self-service password resets and verification are paused. Existing verified staff retain access. New organizers still require verified accounts, including superusers.

Set `EMAIL_ENABLED=1` on web and workers after configuring SMTP and Celery. Restart both. Unverified players will need to verify before registering or accepting invites. Check any previously queued email jobs before restarting delivery. The email setup instructions below apply when enabled.

## Local development

Use Python 3.13. Create a virtual environment and install requirements.

```sh
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
export DEBUG=1
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

Open http://localhost:8000. Debug mode uses SQLite and console email unless configured otherwise. SQLite is for UI development only and cannot validate concurrent allocation. To deliver queued email locally, run `.venv/bin/python manage.py shell -c "from league.tasks import drain_jobs; drain_jobs()"` after signup, then open the link printed by the console email backend. Configure Redis and run Celery worker and beat for continuous processing.

## PostgreSQL deployment

Copy .env.example to .env and fill in a randomly generated SECRET_KEY, a database password and the URLs. Generate a key with `python3 -c 'import secrets; print(secrets.token_urlsafe(64))'`. Compose also needs POSTGRES_PASSWORD in .env matching the password in DATABASE_URL. Use URL-encoded credentials in URLs.

```sh
docker compose up -d --build postgres redis
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py collectstatic --noinput
docker compose up -d --build
```

Compose mounts a shared staticdata volume at /app/staticfiles for web and the collection command. For other deployments, collect static files into the image or a shared volume before starting web processes. Terminate TLS at a trusted reverse proxy, set PUBLIC_URL, ALLOWED_HOSTS and CSRF_TRUSTED_ORIGINS, and restrict direct access to application ports. Only trust forwarded HTTPS headers from that proxy. Keep secrets in a managed secret store. Use managed PostgreSQL backups, Redis persistence and private networking.

## Administrator provisioning

Create an ordinary account through signup and verify the email link. An operator with server access can grant individual permissions with the following command. Each administrator uses their own account. There is no default administrator password.

```sh
docker compose run --rm web python manage.py provision_admin organizer@example.com view_tournament change_tournament view_registration change_registration
```

Permissions are replaced by the command. Staff can sign in at /login and open /admin. Use least privilege. For a trusted full-access operator, run `python manage.py createsuperuser` with the same lowercase email address for username and email. Sign in at /login, select **Send verification email**, and confirm the link in the mailbox. The worker must be running to deliver the message. Verification creates the missing league account and unlocks /admin. Public signup never grants staff privileges. Admin actions are recorded in Audit. MFA is not implemented. Use an identity-aware proxy for additional administrator protection.

## External services

- SMTP host, port, username, password and verified sender are required for real verification and reset links. Links expire after 30 minutes and are single-use. Email verification confirms mailbox access.
- For Sheets, set SHEET_ID and GOOGLE_APPLICATION_CREDENTIALS to a securely mounted service account JSON file path. Enable Sheets API and share the spreadsheet with the service account as editor. Create a tab named Registrations with headers ID, Tournament, Team, Email, Status. The worker writes stable rows and retries failures. The admin console shows job status and permits retry. Do not sort or insert rows in the managed tab. Use a separate tab for reporting.
- Use licensed images on a CDN for event banners. The included SVG is original artwork. Configure CDN caching for static assets and disable caching of authenticated responses.

## Data and operations

PostgreSQL owns registration state. A row lock on the tournament serializes slot allocation. Database constraints protect account, email and UID uniqueness per event. A rejected registration retains its reservation and UID to prevent repeat entry.

The database outbox is committed with each registration. Celery beat schedules worker polling every five seconds. Workers claim jobs using PostgreSQL SKIP LOCKED and leases. Delivery is at least once. Email can be delivered twice after a worker crash. Sheets writes are repeatable. Monitor /health, worker queue depth, failed Job rows, database locks, connection usage, gateway errors and application logs. Send stdout and stderr to a centralized logging service. Set alerts on failures and backlog. Each web process owns a bounded database pool. Size DB_POOL_SIZE against the total number of processes and database connection limits. Scale web replicas and workers independently.

## Tests

```sh
DEBUG=1 .venv/bin/python manage.py test
```

Run against a dedicated PostgreSQL database with DATABASE_URL set to exercise the threaded slot allocation test. The suite covers duplicate UIDs, verification tokens, access control and queue retries. SQLite skips the row-lock test. Never point tests at production.

## Load testing

Install k6 separately. Use an isolated PostgreSQL and Redis deployment with an email sink and a fresh database. Rate limits apply per source IP. On the isolated test deployment only, set ISOLATED_LOAD_TEST=1 and LOAD_TEST_RATE_MULTIPLIER=500 before starting web processes. Production limits should remain enabled.

```sh
export ALLOW_LOAD_SEED=1
export LOAD_PASSWORD='temporary-long-test-password'
export USERS_FILE=/tmp/bgmi-load-users.json
.venv/bin/python manage.py load_seed
k6 run -e BASE=http://localhost:8000 -e EVENT=1 -e USERS_FILE=$USERS_FILE load/registration.js
k6 run -e BASE=http://localhost:8000 -e RUN=unique-run-id -e LOAD_PASSWORD=$LOAD_PASSWORD load/accounts.js
```

Use the event ID printed by the seed command. Run the registration scenario as a single opening burst and inspect checks and HTTP failures alongside p95 latency. The account scenario measures verification-link requests through signup and queue delivery. Inspect worker throughput and email sink delivery separately. Remove the temporary credentials file securely afterward. The registration loop repeats and therefore exercises idempotency after the first attempt. The scripts use 2,000 virtual users.

No 2,000-user production capacity claim has been established. Run these tests against the intended infrastructure before opening registration. Watch PostgreSQL lock wait times, Argon2 CPU and memory, connection pool saturation, queue lag and Redis latency. Scale web replicas for CPU pressure, tune database pools for available connections and add workers for queue lag. A single hot tournament row serializes reservations and may be the limiting factor.

Run `DEBUG=1 .venv/bin/python manage.py seed_demo` to enable 10 free squad slots each for BGMI and Free Fire in local SQLite. This leaves production capacity unchanged.

## Cinematic interface

The homepage loads a local Three.js renderer on demand. Procedural geometry, surface grain, lighting and smoke are generated in the browser. A static SVG is available when WebGL or motion is unavailable. Three.js is vendored under its MIT license in league/static/league/vendor. Intro playback is limited to once per browser session and can be replayed or skipped.

## Cinematic homepage and deployment

The homepage uses an original procedural Three.js crate, city geometry, lighting and particle effects. Original SVG skyline and podium art provide lightweight static scenery. Event banners can be supplied through the organizer console. No third-party game artwork is bundled. The six-second intro plays once per browser session, with manual replay and a reduced-motion fallback. The scene loads only on the homepage.

Run `DEBUG=1 python manage.py test` and `DEBUG=1 python manage.py collectstatic --noinput` before deployment. Existing Docker and Vercel instructions remain in this README and VERCEL.md. Vercel requires a separately hosted worker and scheduler for email and Sheets jobs. Run database migrations before starting the application.

### Local performance observations

A read-only homepage benchmark against the Django development server and SQLite used 2,000 requests with eight client threads. All 2,000 succeeded in 2.51 seconds, approximately 795 requests/second, with 9.9 ms median and 13.0 ms p95 latency. A 64-thread attempt produced connection resets and is unsuitable for capacity estimation. These measurements exclude browser rendering, login and registration. They do not establish support for 2,000 concurrent active users.

For production capacity validation, run the k6 scenarios in `load/` against an isolated PostgreSQL/Redis deployment with the intended worker and web topology. Observe database lock waits, pool saturation, CPU and queue lag. Use the documented test-only rate-limit override. Test on representative GPUs for 60 FPS validation.

### Optional cinematic video

The procedural Three.js scene is the default. To use licensed or original video for the homepage background, place optimized WebM and/or MP4 files in a Django static directory and set `CINEMA_VIDEO_WEBM` and/or `CINEMA_VIDEO_MP4` to their static-relative paths. Set `CINEMA_POSTER` to a matching static-relative poster path. For example, use `league/media/arena.webm`, `league/media/arena.mp4` and `league/media/arena.jpg`. Run collectstatic after adding assets.

Video is muted, inline and looping. Playback pauses offscreen or in a hidden tab. If playback fails or reduced motion is enabled, the site uses the procedural scene or static artwork. The intro remains a separate procedural sequence. No video footage is included. Supply appropriately licensed footage and a compressed poster for a cinematic video deployment.

The six-second intro uses an interpolated camera track, impact dust, hinged lid, independent atmospheric layers and a logo reveal. WebGL context loss falls back to static artwork. Software rendering automatically uses a lower quality setting. The page remains usable without the 3D scene.
