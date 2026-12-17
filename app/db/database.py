from pathlib import Path
import os
import sqlite3
import tempfile

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _default_data_directory() -> Path:
    if os.access(PROJECT_ROOT, os.W_OK):
        return PROJECT_ROOT
    return Path(tempfile.gettempdir()) / "shopwise"


def _shopping_database_path() -> Path:
    configured = os.environ.get("SHOPWISE_DB_PATH")
    if configured:
        return Path(configured).expanduser().resolve()
    return (_default_data_directory() / "shopping.db").resolve()


DB_PATH = _shopping_database_path()
SQLITE_BUSY_TIMEOUT_MS = 5000


def get_account_database_path(
    shopping_db_path: Path | str | None = None,
) -> Path:
    configured = os.environ.get("SHOPPING_AUTH_DB")
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(shopping_db_path or DB_PATH).expanduser().resolve().parent / "accounts.sqlite3"


def _configure_connection(connection: sqlite3.Connection) -> sqlite3.Connection:
    connection.row_factory = sqlite3.Row
    connection.execute(f"PRAGMA busy_timeout = {SQLITE_BUSY_TIMEOUT_MS}")
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def connect_readonly(path: Path) -> sqlite3.Connection:
    """Open an existing database in read-only mode with bounded lock waiting."""
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Database not found: {path}")
    uri = f"{path.as_uri()}?mode=ro"
    connection = sqlite3.connect(
        uri,
        uri=True,
        timeout=SQLITE_BUSY_TIMEOUT_MS / 1000,
    )
    return _configure_connection(connection)


def connect_writable(path: Path) -> sqlite3.Connection:
    """Open an existing database for writes without allowing implicit creation."""
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Database not found: {path}")
    uri = f"{path.as_uri()}?mode=rw"
    connection = sqlite3.connect(
        uri,
        uri=True,
        timeout=SQLITE_BUSY_TIMEOUT_MS / 1000,
    )
    return _configure_connection(connection)


def get_connection() -> sqlite3.Connection:
    """Create a connection to the local SQLite database."""
    return connect_readonly(DB_PATH)


def get_writable_connection() -> sqlite3.Connection:
    """Create a connection for explicitly owned writable shopping operations."""
    return connect_writable(DB_PATH)
