"""Check exact local V2 database copies without performing a migration."""
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
data=ROOT/"data"
if not (data/".shopwise-v2").is_file():sys.exit("V2 database marker missing.")
os.environ["SHOPWISE_DB_PATH"]=str(data/"shopping.db")
os.environ["SHOPPING_AUTH_DB"]=str(data/"accounts.sqlite3")
sys.path.insert(0,str(ROOT/"backend"))
from app.migrations.schema import verify
verify()
print("Shopwise database schema verified.")
