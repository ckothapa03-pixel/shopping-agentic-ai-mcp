# Deployment boundary
This release is a local development milestone, not an externally exposed service.
The local launcher binds only to 127.0.0.1 and requires explicit V2 copies.
Before public deployment: PostgreSQL migration and rollback rehearsal, HTTPS and
secure cookies, trusted reverse proxy, centralized secret management, production
rate limits, abuse monitoring, backup/restore, real SMTP and Gemini acceptance,
security/load testing, order fulfillment and payment integration. No production
Docker or hosting configuration has been certified in this milestone.
