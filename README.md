# Shopwise — AI-assisted commerce

Angular storefront, FastAPI commerce API, SQLite local development copies, Gemini
and MCP tools, and policy RAG. Includes verified-buyer product reviews with rating/sort filters and active coupon discovery. The original Streamlit installation remains separate.

## Features

- Catalog search, filters, product comparison and recommendations.
- Cart, wishlist, address management, coupons, checkout (cash on delivery), and order history.
- Registration, password login, email OTP, password reset and authenticated account operations.
- Gemini shopping assistant with MCP catalog tools, bounded policy retrieval and product-specific recommendation cards.
- Product reviews, verified-buyer review submission and editing, and responsive Angular pages.

## Quick start (Windows)

A fresh clone contains source code, not real customer data. Its optional demo catalog
uses synthetic products, reviews and coupons. Run these commands **only for a fresh clone**:

```powershell
python -m venv .venv
& ".\.venv\Scripts\python.exe" -m pip install -r backend\requirements-ai.txt
& ".\.venv\Scripts\python.exe" tools\setup_demo.py
cd frontend
npm ci
cd ..
```

For an already initialized Shopwise installation, skip the above setup. Start both services:

```powershell
& ".\.venv\Scripts\python.exe" tools\start_local.py
```

Open http://127.0.0.1:4200/ and stop both services with Ctrl+C. The launcher checks
ports and waits for the backend before starting the frontend. Existing data is
never overwritten by setup. See [local configuration](deploy/README.md) and
[demo walkthrough](docs/DEMO.md).

## Architecture

```text
backend/app/
  api/                  HTTP routes and request/response adapters
  core/                 configuration, database, sessions, money, logging
  domains/
    accounts/           registration, login, OTP, email, identity
    catalog/            product queries and reviews
    commerce/           cart, coupons, addresses, checkout, orders
  ai/                   assistant, MCP, RAG, conversation persistence
  migrations/           schema initialization and validation
  schemas/              validated HTTP data models
frontend/src/app/       Angular core, feature pages and shared components
tools/                local operations and one-command launcher
deploy/                 local private configuration
docs/                   maintained architecture and operations
e2e/                    browser regression tests
```

Each domain owns its business logic and persistence. API endpoints remain stable.
No new database or schema changes are required.

## Verification
```powershell
cd "$HOME\Downloads\Shopwise-V2\backend"
& "..\.venv\Scripts\python.exe" -m unittest discover -s tests
cd ..\frontend
npm run build
```
For development linting, install `backend/requirements-dev.txt` and run `ruff check app tests` from backend. Use backend/requirements-ai.txt for the optional Gemini/MCP SDK dependencies.
Local configuration lives only in deploy/.env (never commit it). The launcher preserves an existing file or copies the old root/backend configuration once. With no legacy file it creates an empty private file. Optional SHOPWISE_API_PORT and SHOPWISE_WEB_PORT select the local ports (defaults 8000 and 4200). Live Gemini and SMTP
delivery require a configured account, approved provider/model and local testing.
No external calls are needed for regression tests.

## Data and safety
Local data, environment files, virtual environments, generated bundles, caches
and backups are excluded from Git. Order placement and private account actions
require ordinary UI confirmation; the model cannot invoke those operations.
This is a locally runnable portfolio project, not a hosted commerce service.
See [architecture](docs/ARCHITECTURE.md), [operations](docs/OPERATIONS.md) and [local configuration](deploy/README.md).

### Restore product pictures from your original project
Use `python tools/import_media.py --source "<original project folder>"` to restore existing user-owned images. Only original product-name associations and exact-name image filenames are accepted; numeric filenames alone are not trusted. Labeled illustrations are distinct from actual photos. Unavailable images remain labeled.
