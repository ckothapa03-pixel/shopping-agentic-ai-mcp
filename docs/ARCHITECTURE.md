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
- `api/main.py`: application factory, startup and router assembly.
- `api/errors.py`, `api/cookies.py`: consistent HTTP errors and session cookie settings.
- `api/routes/`: domain HTTP adapters, including separate address handlers.
- `repositories/chat_repository.py`: optimistic-concurrency storage; no conversation SQL in routes.
- `services/chat.py`: legacy-result cleanup and batched catalog card hydration.
- `repositories/reviews.py`, `repositories/coupons.py`: bounded read queries and no reviewer identifiers in public results.
- `frontend/src/app/features/`: component controllers and external templates; cart, checkout and wishlist are separate lazy-loaded pages.

## Configuration
Keep runtime secrets only in the ignored local `backend/.env` or deployment environment. The checked-in `.env.example` is a template with no secret values. No database schema changes are required for 0.5.0.
