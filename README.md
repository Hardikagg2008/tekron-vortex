# TEKRON 3.0 · Vortex Club

The esports site for BGMI, Free Fire and Real Cricket at Newton School of Technology, Ajeenkya DY Patil University, Pune. The festival runs **29–31 January 2027**. Registration is free.

Real Cricket takes individual entries. BGMI and Free Fire captains register four starters and an optional substitute without accounts. Player 1 is the captain. Save the team ID after submission. The Match Centre shows published fixtures, results and standings. Organizers manage tournaments and registrations through the staff console.

## Run locally

The project targets Python 3.13. Start in a fresh terminal at the repository root. If you already have a working virtual environment, skip the first two commands. These commands use a local SQLite database. Clearing inherited service settings first prevents a local migration from targeting a configured remote database.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
unset DATABASE_URL REDIS_URL SECRET_KEY VERCEL VERCEL_URL
export DEBUG=1 EMAIL_ENABLED=0 PUBLIC_URL=http://127.0.0.1:8000
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

Open [the local site](http://127.0.0.1:8000/). To enable sample slots in eligible local events, stop the server and run `.venv/bin/python manage.py seed_demo` in the same shell. Restart the server afterward. Use fictional players and test UIDs.

The development server and debug mode are for local use only. Django reads process environment variables directly. Docker Compose loads its own environment file.

## Check a change

In the same local environment, install Ruff once with `.venv/bin/python -m pip install ruff==0.17.8`.

```sh
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python manage.py test
git diff --check
```

Use `.venv/bin/ruff format .` to apply formatting. SQLite skips the registration races. Run `sh load/test-postgres.sh` with Docker to test against isolated PostgreSQL. For the account-free registration benchmark, start Docker Desktop and run `sh load/test-postgres.sh --load`. This creates a disposable PostgreSQL 17 container, runs the slot and duplicate race tests and sends synthetic rosters to a local Django test server. It disables email, Sheets and Turnstile. It raises the test-only IP limit because all clients use loopback. The benchmark skips the minimum form completion time but still validates signed forms.

The benchmark uses up to 20 concurrent clients across three games. It checks 300 confirmations, 18 duplicate rejections, 32 full-event responses and the local sheet export counts. Reported timings cover submission through the HTTP response headers. They exclude form loading, receipt rendering, cloud latency and the Google Sheets sync. Never point test tools at the live event.

## Working on the site

| Area | Where to start |
| --- | --- |
| Page styles and scripts | [Styles](league/templates/league/styles.html) and [scripts](league/templates/league/scripts.html) control which files each page loads. |
| Artwork and animation | [Frontend assets](league/static/league/) include WebP scenes in `artwork/`, high-resolution card images and the intro modules. |
| Public content | Follow the [publishing guide](league/PUBLISHING.md) for approved images, links and partner details. |
| Registration | [Models](league/models.py) define the roster and [services](league/services.py) handle registration. |
| Deployment | See the [Vercel guide](VERCEL.md) or the [Compose configuration](compose.yaml). |

Django serves the frontend directly without a JavaScript build step. Keep original or licensed media in the public asset folders. Everything served as a static file is public.

## Before deployment

1. Give development, preview and production separate credentials and databases. Use [the environment template](.env.example) for variable names. Set actual values in the hosting provider’s secret settings. Keep service account files outside the repository and container build context.
2. Disable debug mode, generate a unique production secret key and restrict allowed hosts and trusted origins to the domains in use. Set the HTTPS public URL. Configure a trusted proxy to replace forwarded headers and prevent direct access to the application port.
3. Confirm the target database and a recent, restorable backup before running migrations. Review the migration plan. Run `python manage.py check --deploy` with production settings and resolve warnings. Apply approved migrations before serving code that depends on them.
4. Collect static files during the build or release. Check the homepage, sign-in and tournament pages after deployment. Monitor errors and background job failures without logging credentials or player details.

For Docker Compose, configure a private environment file using the template. Set the database service password separately and use its URL-encoded equivalent in the connection string. Run migrations and static collection with the web service before starting the application. Keep the database and Redis on private networks.

The private Google Apps Script reads registrations every five minutes. The optional worker-based export is separate. Leave unused integrations unconfigured. Verify delivery in staging before relying on an integration.

## Accounts and privacy

- Public sign-up is disabled. Only enter details with each player’s permission. Do not collect government ID numbers. Limit access to roster data and set a deletion date before registration opens.
- Organizer access is restricted to one verified Google identity. Password sign-in, password resets and public account creation are disabled. See [Google sign-in setup](VERCEL.md#google-sign-in). Enable two-step verification for the organizer’s Google account.
- Keep player UIDs, registration exports, QR passes and private match details out of public posts, logs and screenshots.
- Before pushing, review `git status --short` and `git diff --cached` locally. Check for accidental exports, environment files, tokens and private keys. Ignore rules do not protect files already tracked by Git.

## Reporting a security issue

Contact the maintainers privately. Use GitHub’s **Report a vulnerability** option if available. Include the affected feature, expected behaviour and a redacted example. Do not post working credentials, private player data or exploit details in a public issue.

If a real credential is exposed, revoke or rotate it immediately with its provider. Update affected deployments and review access logs. Removing the text from the latest commit alone leaves earlier copies accessible.

Further reading — [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) and [GitHub secret scanning](https://docs.github.com/en/code-security/concepts/secret-security/secret-scanning).

- Rejection preserves the roster and releases one slot. Reinstatement requires free capacity. Existing UID and captain duplicate checks still apply.
- Before a release, verify database recovery on an isolated copy. Keep backups private and agree on a retention date for database records, Sheets, exports and backups with the club. No automatic deletion is scheduled here.
