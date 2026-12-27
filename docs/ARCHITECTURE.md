# Architecture
The system is a modular monolith, not a collection of microservices.
Angular calls the same-origin development proxy; FastAPI owns authentication,
validation and business operations. The two local SQLite database copies are
explicitly bound by the launcher. The isolated MCP subprocess receives the shopping database path (not an account identity or account database path) and registers only seven public catalog/policy tools. Public-policy retrieval is enforced inside the tool, independently of model permissions.

```mermaid
flowchart LR
  UI[Angular feature pages] --> API[FastAPI routes]
  API --> S[Commerce services]
  S --> DB[Repositories]
  DB --> DATA[(V2 databases)]
  API --> AG[Shopping assistant]
  AG --> LLM[Gemini]
  AG --> MCP[Read-only MCP tools]
  MCP --> DB
  AG --> SELECT[Verified recommendation selection]
  SELECT --> UI
```

The final model reply is structured: a short message plus selected product IDs and
separate reasons. IDs must have been retrieved in the current turn. Budget,
availability, explicit topic and current records are independently checked.
Natural-language relevance checking is conservative and heuristic, not a guarantee
of perfect semantic understanding. If validation fails, no unverified cards
are shown; the shopper can clarify rather than getting unrelated products.
Prices and availability are reloaded when the API displays cards.

## Code boundaries
- `api/`: HTTP adapters, consistent errors and session cookie settings.
- `core/config.py`: single root configuration boundary; process environment wins. MCP does not load dotenv.
- `core/database.py`: explicit read-only and writable database connections.
- `domains/accounts/`: authentication, OTP, email delivery, login protection, account identity.
- `domains/catalog/`: catalog and review queries.
- `domains/commerce/`: cart, addresses, orders, checkout, coupon rules and persistence.
- `ai/conversations.py` and `ai/presentation.py`: session-owned chat persistence and batch card hydration.
- `migrations/`: database initialization and validation, never implicit in queries.
- `frontend/src/app/features/`: separate controllers and templates for feature pages.

## Configuration
Runtime secrets belong in root `.env`, ignored by Git. The trusted local backend launcher copies an existing
`backend/.env` once if the root file is absent, preserving the old copy and never overwriting an existing root file.
Use root `.env.example` for fresh installations. The MCP subprocess reads only its passed environment; it
does not reload SMTP credentials or the account database path from a dotenv file.
No database schema changes are required for this refactor.
