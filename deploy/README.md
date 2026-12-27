# Local configuration

Shopwise runs locally with Angular, FastAPI and existing SQLite database copies.
The private deploy/.env is created or migrated by the launcher and ignored in Git.
Set optional SHOPWISE_API_PORT, SHOPWISE_WEB_PORT, GEMINI_API_KEY, GEMINI_MODEL,
GEMINI_TIMEOUT_SECONDS, SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD,
SMTP_FROM_EMAIL and SMTP_USE_TLS in that file. No Docker or PostgreSQL is required.
