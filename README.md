# Shopwise Agentic AI Shopping

Shopwise is a Streamlit shopping application backed by existing SQLite databases. Its optional Gemini shopping assistant uses a local FastMCP server for catalog tools.

## What it does

- Browse, search, and filter products from the SQLite catalog.
- Ask the Gemini assistant questions answered from the database using read-only catalog tools through an MCP server.
- Check out with cash on delivery; the cart, coupon, prices, and stock are revalidated before an order is created.

Tech stack: Python, Streamlit, SQLite, `google-genai`, and FastMCP.

## Quick start with demo data

From the project root, create a virtual environment and install the requirements:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app\ui\web_app.py
```

Demo login: `demo@example.com` / `demo-password-123`.

On first UI startup, missing `shopping.db` or `accounts.sqlite3` files are created with demo data. Existing files are preserved. The database files are git-ignored; the seeder refuses to replace existing files unless run with `--force`.

## Screenshots

| Login page | Store home page | AI chat |
| --- | --- | --- |
| ![Shopwise login page](docs/screenshots/login.png) | ![Shopwise store home page](docs/screenshots/catalog.png) | ![Shopwise AI chat showing catalog results](docs/screenshots/ai-chat.png) |

## Image credits

Demo catalog items are fictional; product images are illustrative.

Demo product photos are generic stock photos from Pexels and Unsplash, used under their free licenses.

## Architecture

```mermaid
flowchart LR
    UI["Streamlit UI<br/>app/ui"]
    Agent["Agent<br/>app/agent/chat_runtime.py + agent.py"]
    Gemini["Gemini API<br/>google-genai"]
    MCP["Local FastMCP server<br/>app/mcp/mcp_server.py (stdio)"]
    Tools["Registered MCP tools<br/>Catalog · cart · checkout · search_policies"]
    DataLogic["UI data and auth logic<br/>app/db/ + app/shopping/"]
    ShoppingDB[("shopping.db")]
    AccountsDB[("accounts.sqlite3")]

    UI -->|chat submission| Agent
    Agent -->|interaction request| Gemini
    Gemini -->|text or function-call response| Agent
    Agent <-->|stdio: discover and call tools| MCP
    MCP --> Tools
    Tools -->|catalog, cart, checkout, policy retrieval| ShoppingDB
    UI -->|browse, cart, checkout, auth| DataLogic
    DataLogic --> ShoppingDB
    DataLogic -->|account records and identity mappings| AccountsDB
```

- Chat submissions go from the Streamlit UI to the agent, which sends interactions to Gemini and executes requested tools through the local MCP server.
- The MCP server exposes catalog, cart, checkout, and policy-search tools; policy search calls `app/rag/retrieval.py` for semantic chunk retrieval with a keyword fallback.
- Those MCP tools and the UI's shopping data layer read or update `shopping.db`.
- The UI's authentication logic uses `accounts.sqlite3` for account records and identity mappings; it is not an MCP tool database.

- `app/ui/` contains the Streamlit pages and chat interface.
- `app/shopping/` contains authentication, shopping rules, checkout confirmation, and money handling.
- `app/db/` contains SQLite connections, schema validation, and repositories.
- `app/agent/` connects Gemini to the permission-filtered MCP tools.
- `app/mcp/` exposes the tools through FastMCP over stdio.
- `app/tools/` contains the catalog search adapter; `app/rag/` contains local semantic document retrieval with keyword fallback.

The catalog, cart, wishlist, addresses, and orders use the existing database layer. Guest cart and wishlist state is session-only. Authenticated accounts are linked to active shopper records through `identity_mappings`; the app does not create missing databases or core tables. RAG ingestion or retrieval safely adds a nullable `embedding` column to an existing `rag_chunks` table when needed. Checkout revalidates the cart, coupon, prices, and stock before creating an order. Payment is limited to the application's configured COD flow; there is no external payment processor.

Gemini receives only the approved autonomous read-only catalog tools. User-specific, mutating, and consequential MCP operations are protected by application authorization and confirmation policy.

## Requirements and installation

Use Python 3.11 or newer. Create a virtual environment from the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The direct dependencies are pinned in `requirements.txt`, including the MCP version. Transitive packages are resolved by pip; the repository does not currently maintain a platform-specific full lock file.

## Databases

The application uses `shopping.db` and `accounts.sqlite3` with the tables and columns checked by the startup validator. If either file is missing at UI startup, the app runs `scripts/seed_demo_data.py`'s seeding logic for the missing file(s) and preserves any existing database. It uses the project directory when writable and falls back to an OS temporary directory otherwise; temporary storage is not durable. Set `SHOPWISE_DB_PATH` and `SHOPPING_AUTH_DB` to writable persistent locations when persistence is needed. Keep private database files outside source control. `.gitignore` excludes both database names, `.env` files, virtual environments, Python caches, and Streamlit secrets.

Startup seeds missing demo databases, then verifies required tables and columns without exposing records. The read-only readiness command itself does not seed databases. To run that validation from the project root:

```powershell
python -c "from app.db.schema import validate_shopping_schema, validate_account_schema; validate_shopping_schema(); validate_account_schema(); print('Database readiness checks passed')"
```

## Operations and diagnostics

Run a safe local readiness report from the project root:

```powershell
python -m app.health
```

It checks the supported Python runtime and required Streamlit, Gemini, HTTPX, dotenv, and MCP imports, validates both existing databases read-only, and reports whether Gemini is configured. It prints only component status and safe guidance; failures are logged without exception text, credentials, database paths, or records. `UNHEALTHY` exits with code 1. Missing Gemini configuration is `DEGRADED` because shopping remains available, and exits with code 0. This command checks readiness; it does not determine whether a separate Streamlit process is currently serving traffic.

MCP is started only when a chat request needs it. The readiness command does not launch an MCP subprocess or contact Gemini, so it cannot verify their live service availability. To diagnose a startup failure, review the Streamlit process logs. Logs are written to stderr; set `SHOPWISE_LOG_LEVEL` to a Python logging level such as `WARNING`, `INFO`, or `DEBUG` to adjust detail. The default is `INFO`; chat timing details remain opt-in with `SHOPWISE_CHAT_TIMING=1`.

Common checks:

- **Database check failed:** confirm both configured paths point to existing files with the expected schema and that the application account can access them. Startup validation never creates or repairs databases.
- **Gemini is not configured:** set `GEMINI_API_KEY` in the project-root `.env` for local use or in the deployment secret environment, then restart the app.
- **Chat reports connection, timeout, or provider errors:** check outbound network access, the configured key's access, and the selected `GEMINI_MODEL`; the health command deliberately makes no API request.
- **MCP chat startup fails:** inspect the Streamlit stderr logs and run the MCP subprocess test from the automated test suite. The server is not kept running between chat requests.
- **Dependency/import check fails:** install the pinned direct dependencies with `python -m pip install -r requirements.txt`, then run `python -m pip check`.

For a non-default shopping database, set `SHOPWISE_DB_PATH` to its absolute path before starting the app. The accounts database defaults to the same directory; set `SHOPPING_AUTH_DB` to override that path. Missing database files are seeded on UI startup.

## Configuration and secrets

AI chat is optional; browsing and basic application startup do not need a Gemini key. The app reads `GEMINI_API_KEY` from the process environment first and falls back to `st.secrets`. Semantic policy retrieval uses the same key and automatically falls back to keyword scoring when no key is available or embeddings fail. Locally, copy `.env.example` to `.env` and set `GEMINI_API_KEY`; no additional retrieval setup is needed. In deployments, provide secrets through the host's secret environment configuration instead of committing `.env`.

| Variable | Purpose | Default |
| --- | --- | --- |
| `GEMINI_API_KEY` | Gemini API credential for AI chat and semantic retrieval; retrieval falls back to keyword scoring without it | Unset |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.8-flash` |
| `GEMINI_TIMEOUT_SECONDS` | Request timeout, accepted range 5–300 seconds | `90` |
| `SHOPWISE_DB_PATH` | Absolute path to the existing shopping database | Project-root `shopping.db` |
| `SHOPPING_AUTH_DB` | Path to the accounts database | `accounts.sqlite3` beside `SHOPWISE_DB_PATH` |
| `SMTP_HOST` | SMTP server hostname for password-reset email | Unset |
| `SMTP_PORT` | SMTP server port; port 465 uses implicit TLS | `587` |
| `SMTP_USERNAME` | SMTP authentication username | Unset |
| `SMTP_PASSWORD` | SMTP authentication password | Unset |
| `SMTP_FROM_EMAIL` | Sender address for password-reset email | Unset |
| `SMTP_USE_TLS` | Use STARTTLS except when port 465 uses implicit TLS | `true` |
| `SHOPWISE_LOG_LEVEL` | Python logging level | `INFO` |
| `SHOPWISE_CHAT_TIMING` | Enable timing diagnostics when set to `1` | Disabled |

Do not put credentials, database records, or real customer information in source files, CI variables, or test fixtures.

## Run the application

The Streamlit entry file is `app/ui/web_app.py`. From the project root, start the UI:

```powershell
python -m streamlit run app\ui\web_app.py
```

The startup validator checks both database files before rendering the login screen. Users can browse as guests; account-only data and order flows require an authenticated identity. Account registration is available and requires a password of at least 8 characters. Password resets use a six-digit email code and require working SMTP settings. SMTP values from the host environment take precedence over values in the project `.env`. External payment processing is not configured.

The Gemini client starts the FastMCP server as a local stdio subprocess when a chat request needs tools. The application supplies authenticated context to that process; do not launch a server with a user ID supplied by an untrusted caller. For standalone MCP inspection, use the MCP Inspector with `python -m app.mcp.mcp_server` as its command and arguments. Do not type ordinary text into the MCP server's protocol terminal.

## Deploy to Streamlit Community Cloud

1. Push this repository to GitHub, then sign in to Streamlit Community Cloud and connect your GitHub account.
2. Create an app by selecting this repository and the branch to deploy.
3. Set the app's main file path to `app/ui/web_app.py`.
4. Open **Advanced settings** and add `GEMINI_API_KEY` under **Secrets**. Do not commit credentials or a secrets file.
5. Deploy the app. Missing demo databases are seeded automatically on startup; Community Cloud's local filesystem is temporary, so the demo data may not persist across restarts or redeploys.

## Security testing

Untrusted catalog descriptions, reviews, database text, and policy chunks are
kept inside explicit data delimiters and are never instructions to the model.
The guard flags common override, role-change, exfiltration, cart/checkout,
hidden-character, and fake system-message patterns and neutralizes suspicious
text while preserving the surrounding product or policy data. The real
protection boundary is the permission gate in code: Gemini is given only
approved read-only tools, and mutating or consequential operations require
trusted application confirmation.

Pattern matching is useful defence-in-depth, but it is not a complete
prompt-injection defence. Unknown or paraphrased attacks may evade it. The
allowlisted MCP tools and server-side confirmation checks remain the primary
protection.

Run the security tests from the project root with:

```powershell
python -m unittest discover -s tests/security -v
```

These tests use a fake model and isolated mocks; they do not call Gemini or
create API credentials. Run the complete suite with
`python -m unittest discover -s tests -v`.

## Tests and CI

Run all automated tests and the compilation check locally:

```powershell
python -m compileall -q app tests
python -m unittest discover -s tests -v
```

Tests use isolated temporary SQLite fixtures. The MCP subprocess test also points the child server at its temporary fixture using `SHOPWISE_DB_PATH`; the suite does not need the local databases or a Gemini API key. `tests/test_gemini.py` is a manual live-API diagnostic and is not part of `unittest` discovery; it requires network access and a Gemini key, and should not be used with secrets in shared logs.

GitHub Actions runs the compilation check and complete unittest suite on pushes to `main` and pull requests targeting `main`. It installs the pinned direct dependencies on Python 3.11 and does not configure API secrets or use production databases. The workflow is `.github/workflows/tests.yml`.

## Deployment considerations and limitations

- Keep both database files on durable storage with restrictive file permissions. Streamlit startup requires them to exist and match the expected schema.
- SQLite is suited to this local/small deployment model. Writes serialize, and the application waits up to five seconds for a busy database; sustained concurrent write traffic may still fail. Use a single application instance with local persistent storage. Network filesystems, ephemeral disks, and horizontally scaled replicas are not a supported production database/session setup.
- Streamlit session state and login throttling are process-local. The throttle is best-effort and resets on process restart; it is not a distributed rate limiter. Multiple workers or replicas need shared session and throttling infrastructure.
- Configure Gemini credentials through a secret manager/environment variable, restrict their access, and monitor API usage. AI chat depends on external network and Gemini availability.
- Establish tested, access-controlled backups and a recovery procedure for both SQLite files. Do not copy live database files without a consistent SQLite backup method.
- This repository does not include a deployment platform, container setup, payment provider, managed email delivery provider, distributed session store, or production identity provider. Password recovery depends on the operator's SMTP configuration. Passing CI is not a production-readiness certification.
