# Architecture
The system is a modular monolith, not a collection of microservices.
Angular calls the same-origin development proxy; FastAPI owns authentication,
validation and business operations. The two local SQLite database copies are
explicitly bound by the launcher. The isolated MCP subprocess receives those
same paths and only the public catalog/policy tools are available to the model.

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
