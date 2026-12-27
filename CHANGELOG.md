# Changelog

## Final storefront polish
- Keep assistant state when closing/reopening, show submitted questions immediately, preserve retry drafts and scope scrolling to the assistant.
- Match chat cart quantity controls to the rest of the storefront.
- Add a practical local demonstration guide and accurate one-command setup.


## Portfolio workflow improvements
- Keep Angular, FastAPI, SQLite and local deployment configuration; remove optional container infrastructure.
- Add verified-buyer review creation and editing, synchronized product ratings, and recovery of original product photos with clearly labeled illustrations.


## Deployment foundation
- Consolidate operational files under tools/ and private configuration under deploy/.env.
- Configure local ports from the environment and generate the Angular proxy target from the same API port.
- Add local Docker Compose rehearsal with Nginx and independent database copies; public deployment remains gated.


## Architecture and local configuration update

- Group backend by accounts, catalog and commerce domains; move shared database and money infrastructure to core.
- Centralize root .env loading, safely copy legacy settings once, and prevent MCP from loading local secrets.
- Add one-command local startup with service readiness checks and port-conflict messages.

## 0.5.0
- Refactor API composition, error handlers, cookie policy, delivery address routes and conversation persistence.
- Register only seven public read-only MCP tools; private documents are excluded at the tool boundary.
- Product review browsing, rating filter, sort and pagination; active coupon browsing and checkout removal.
- Split cart, checkout and wishlist feature controllers and extract Angular component templates.
- Add regression tests for reviews, coupons, chat concurrency and direct MCP exposure.
## 0.4.1
- Normalize chatbot budget whitespace and bound regex whitespace matches to prevent
  excessive backtracking.
- Use the per-password random salt as a non-secret credential version instead of
  rehashing password material; password hashing remains PBKDF2-HMAC-SHA256.
  Existing sessions and pending email verification/login codes must be renewed.
- Add regression coverage for whitespace-heavy budgets and credential rotation.
## 0.4.0
- Public-clone setup can generate a synthetic catalog locally without uploading private data.
- Domain-oriented source folders and separated API routers; removed unused legacy CLI.
- Structured recommendation selection validated against retrieved records, stated
  maximum budget, topical relevance and availability. Maximum five product cards.
- Separate product-specific explanation under each card; no raw catalog dump.
- Existing conversation data preserved; previous raw catalog dumps and unverified
  old cards suppressed in the new presentation.
- Safe manifest-based source relocation with private backup, no database migration.
## 0.3.0
Gemini/MCP assistant, email verification and OTP login, guest cart/wishlist merge,
order snapshots and local provider configuration.
## 0.2.0
Angular storefront and retail UI.
## 0.1.0
FastAPI commerce API and isolated local databases.
