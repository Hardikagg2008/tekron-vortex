# Deploy on Vercel

The Django app is auto-detected from manage.py and arena.wsgi. Vercel serves static assets through its CDN. Use a separate PostgreSQL provider such as Neon and a Redis service reachable from both Vercel and your worker host.

## Import

1. In Vercel, choose **Add New → Project**, import `Hardikagg2008/tekron-vortex`, and select the `bgmi` branch. Choose the Django preset if detection does not select it automatically. Leave build and output overrides unset.
2. Add environment variables in Project Settings. Set `DEBUG=0`, a random `SECRET_KEY`, `DATABASE_URL` to the provider's **pooled** PostgreSQL URL with `sslmode=require`, and `REDIS_URL` to a TLS Redis URL supported by redis-py (usually `rediss://...`). Set `PUBLIC_URL=https://your-domain`, `ALLOWED_HOSTS=your-domain`, and `CSRF_TRUSTED_ORIGINS=https://your-domain`. Include your preview host in trusted origins if using custom preview domains. Vercel's deployment hostname is added to ALLOWED_HOSTS automatically.
3. Registration is account-free. Keep EMAIL_ENABLED=0. Production requires TURNSTILE_SITE_KEY and TURNSTILE_SECRET_KEY for registration and lookup. Configure Sheets using the variables in .env.example if needed. Keep all secrets server-side.
4. For an upgrade from 0011, run `python manage.py migrate league 0012` before switching builds. After the new build serves traffic and old requests have drained, run `python manage.py migrate`. Migration 0013 stops if it finds legacy records. Review them privately before proceeding. To roll back code, restore schema 0012 first.
5. Deploy. Visit /health and /tournament. On an isolated preview database, submit an individual entry, a four-player squad and a five-player squad. Check the receipt and staff roster.

Use separate databases and secrets for Preview and Production. Never run preview migrations against production. Set PUBLIC_URL and CSRF_TRUSTED_ORIGINS to the actual environment's origin. Vercel does not automatically load your local .env into deployed settings.

## Registration safeguards

Use a Managed Turnstile widget for each environment and allow only its actual hostnames. Store the secret in server-side environment variables and redeploy after changing keys. Verify the final review step on each host. Never put production keys into tests.

The database counts submissions across workers even without Turnstile. The form ticket is bound to the browser and event and expires after two hours. Shared campus networks may reach the 30 submissions per minute limit.

The club Apps Script reads the private registration feed every five minutes. It does not require Celery. Preserve the blank DOB column for compatibility.

## Optional worker export

Vercel request functions do not run persistent Celery workers. Deploy the same repository on a persistent worker host (for example a container service) with the same DATABASE_URL, REDIS_URL, SECRET_KEY, SMTP and Sheets configuration. Run one worker and one beat scheduler in separate processes.

```sh
celery -A arena.celery worker --loglevel=INFO
celery -A arena.celery beat --loglevel=INFO --schedule=/tmp/celerybeat
```

The scheduler drains the database outbox every five seconds. The optional worker export requires these processes. Mount Google service account credentials securely on the worker. For migrations use a trusted machine with the production environment variables set.

```sh
python manage.py migrate
```

## Google sign-in

1. In Google Cloud, configure Google Auth Platform for OpenID Connect with the email scope. If the app is in testing, add the organizer as a test user.
2. Create a Web application OAuth client. Register `https://tekron-vortex.vercel.app/admin/google/callback` as the production redirect URI. Use a separate development client with `http://localhost:8000/admin/google/callback` for local testing.
3. Set `PUBLIC_URL` to the exact origin used to open the website. Set `GOOGLE_ADMIN_CLIENT_ID` and `GOOGLE_ADMIN_CLIENT_SECRET` in the matching environment and redeploy. Never commit the client secret. Missing credentials leave the console locked.
4. Open `/admin` on that origin. The first visit may require account selection and consent. Only the pinned club identity gets a staff session. A local staff flag or password cannot grant access.
5. The session expires after one hour. A signed browser hint allows a new Google check on returning to the homepage for up to 30 days. Log out of the website to clear both. Use `/?site=1` to view the public site while signed in.

## CLI alternative

Install the Vercel CLI (50.38.0 or later), run `vercel login` and `vercel link`, then configure environment variables in Vercel. Run `vercel deploy` for a preview and `vercel deploy --prod` for production after verifying the database and worker setup.

Serverless instances can scale independently. Use a managed pooled database endpoint and load-test the actual deployment. The Vercel deployment and external services have not been validated in this workspace.

## Recovery and retention

Run `sh load/test-postgres.sh` before launch. It rehearses a PostgreSQL dump and restore inside a disposable container with synthetic registrations and compares every tournament, registration and player field. This drill does not back up production.

For live recovery, pause registrations and the Sheets trigger. Preserve the current state. Restore the last good Neon point into a separate branch with restricted access. Compare registration IDs, player counts, game allocations and recent submissions before switching or merging. Reconcile legitimate entries received after the recovery point. Reapply any deletion requests and dispute holds before restarting sync. Verify the private sheet and public slot counts, then reopen registration.

By 2 March 2027 the club must remove registration data from PostgreSQL, the private spreadsheet and any downloaded exports. Identify unresolved disputes first and keep only the required records until resolution. Check restricted copies and backup expiration. Confirm the spreadsheet has refreshed and that old exports and unnecessary copies are removed. This is an organizer task, not an automatic purge.

## Security operations

Production on Vercel requires both Turnstile keys and DEBUG=0. Production PostgreSQL connections default to sslmode=require and reject weaker modes. Use verify-full with a trusted CA where supported. Public registration and lookup POST bodies are limited to 64 KiB. The application does not accept uploads.

The authenticated Google Sheets heartbeat clears expired Django sessions once per day. If the script stops, run manage.py clearsessions with the correct production settings. The independent GitHub availability workflow checks the lookup widget, /health and /health?check=sync every 15 minutes. It uses GitHub Actions failure notifications. Maintain a subscription to failed workflow runs and update its site URL when switching domains.

The organizer retention preview covers TEKRON 3.0 tournaments starting 29–31 January 2027 IST. Use Registrations to place or release an unresolved dispute hold. This never changes entry status or slot counts. Review excluded entries separately. There is no automatic deletion of registrations or backup data. Before the deadline, review Google Sheets version history, the seven backup tabs, downloaded files and provider recovery windows. Copies in version history can survive clearing visible cells.
