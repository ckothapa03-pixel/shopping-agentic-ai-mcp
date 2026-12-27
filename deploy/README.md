# Local deployment rehearsal

This is an isolated local container deployment, not certified public production.
SQLite remains the current supported datastore. PostgreSQL migration is a separate
implementation, not a connection-string change.

Private settings go in this directory's .env; no example file is required.
Supported optional settings: SHOPWISE_API_PORT, SHOPWISE_WEB_PORT, GEMINI_API_KEY,
GEMINI_MODEL, GEMINI_TIMEOUT_SECONDS, SMTP_HOST, SMTP_PORT, SMTP_USERNAME,
SMTP_PASSWORD, SMTP_FROM_EMAIL, SMTP_USE_TLS. Existing credentials are preserved.

Stop the local app first. From the existing project root:
```powershell
& ".\.venv\Scripts\python.exe" tools\prepare_staging.py
docker compose --env-file deploy/.env -f deploy/docker-compose.yml up --build
```

The preparation tool makes independent SQLite backups, validates integrity and does
not overwrite an existing staging directory. The Compose service cannot mount the
live data directory. Stop local development first so the two copies represent a
consistent point in time. The initializer copies that snapshot into a Docker named volume exactly once, with
ownership assigned to the non-root backend UID. The original snapshot remains
read-only, and subsequent starts reuse the staging volume without overwriting it.

The frontend is the only published port, bound to localhost; backend readiness
gates the frontend. Use the configured SHOPWISE_WEB_PORT (default 4200).
The compose environment deliberately remains development. Never change the bind
to 0.0.0.0 or expose this deployment publicly without completing the production
gates: PostgreSQL schema and transactional repository migration, HTTPS, secure
cookies, trust boundary, rate limits, backup restore, real Gemini/SMTP acceptance,
security and load tests, order fulfillment/payment integration.

Stop: `docker compose --env-file deploy/.env -f deploy/docker-compose.yml down`.
This retains the named staging volume and the original staging snapshot. Docker runtime must be verified on the
target machine; no runtime certification is implied by these configuration files.
