"""Start V2 on loopback only, with the database copies made by setup_local.py."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
data = ROOT / "data"
if data.is_symlink() or not (data / ".shopwise-v2").is_file():
    sys.exit("Run tools/setup_local.py first. A V2 data directory is required.")
for filename in ("shopping.db", "accounts.sqlite3"):
    path = data / filename
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        sys.exit(f"Missing or invalid isolated data file: {filename}")
    if path.stat().st_nlink != 1:
        sys.exit(f"Refusing a hard-linked database: {filename}")
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import load_local_environment, local_ports
load_local_environment(ROOT)
os.environ["SHOPWISE_DB_PATH"] = str(data / "shopping.db")
os.environ["SHOPPING_AUTH_DB"] = str(data / "accounts.sqlite3")
os.environ["SHOPWISE_ENV"] = "development"
os.environ["SHOPWISE_COOKIE_SECURE"] = "false"
os.chdir(ROOT / "backend")
import uvicorn
uvicorn.run("app.api.main:app", host="127.0.0.1", port=local_ports(ROOT).api, proxy_headers=False)
