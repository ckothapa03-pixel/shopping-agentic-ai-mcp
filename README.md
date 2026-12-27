# Shopwise — AI-assisted commerce

Angular storefront, FastAPI commerce API, SQLite local development copies, Gemini
and MCP tools, and policy RAG. Includes verified-buyer product reviews with rating/sort filters and active coupon discovery. The original Streamlit installation remains separate.

## Quick start from a fresh clone (Windows)

The public repository contains source code and an optional synthetic catalog
initializer, not real customer databases. Prices, stock and ratings in that
demo are illustrative; it also includes two synthetic reviews and one synthetic coupon. Product images are optional. To try the application:

```powershell
python -m venv .venv
& ".\.venv\Scripts\python.exe" -m pip install -r backend\requirements-ai.txt
& ".\.venv\Scripts\python.exe" tools\setup_demo.py
cd frontend
npm ci
cd ..
```

Run the two launch commands below from your cloned repository directory (use its
actual path). Guest browsing and password sign-in work without external service
credentials; configure your own optional Gemini and SMTP settings locally.
Never run demo setup on an existing installation. It refuses to overwrite data.

## Development launch (Windows)
After initial setup, run both services in one PowerShell terminal:
```powershell
cd "$HOME\Downloads\Shopwise-V2"
& ".\.venv\Scripts\python.exe" tools\start_local.py
```
The launcher checks for occupied ports, waits for backend readiness before starting Angular,
and stops both servers on Ctrl+C. Alternatively use two separate terminals. For an existing local V2 installation the path is shown below; fresh clones must substitute their own cloned folder:

```powershell
cd "$HOME\Downloads\Shopwise-V2"
& ".\.venv\Scripts\python.exe" tools\run_local.py
```

```powershell
cd "$HOME\Downloads\Shopwise-V2\frontend"
npm start
```

Open http://127.0.0.1:4200/; readiness is http://127.0.0.1:8000/ready.
Do not rerun setup on an existing installation. New installations can use
tools/setup_local.py --source with an original Shopwise folder containing both databases.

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
See docs/ARCHITECTURE.md, docs/OPERATIONS.md and deploy/README.md.

### Restore product pictures from your original project
Use `python tools/import_media.py --source "<original project folder>"` to restore existing user-owned images. Exact photos and labeled illustrations are distinct; unavailable images remain labeled.
