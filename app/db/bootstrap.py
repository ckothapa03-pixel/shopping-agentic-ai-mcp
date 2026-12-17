import shutil
import tempfile
from pathlib import Path

from app.db import database


def _copy_if_missing(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with source.open("rb") as source_file:
            with destination.open("xb") as destination_file:
                created = True
                shutil.copyfileobj(source_file, destination_file)
    except FileExistsError:
        if destination.is_file():
            return
        raise
    except Exception:
        if created:
            destination.unlink(missing_ok=True)
        raise


def ensure_demo_databases(
    shopping_db_path: Path | str | None = None,
    account_db_path: Path | str | None = None,
) -> tuple[Path, Path]:
    shopping_path = Path(shopping_db_path or database.DB_PATH).expanduser().resolve()
    account_path = Path(
        account_db_path or database.get_account_database_path(shopping_path)
    ).expanduser().resolve()
    missing = [
        (path, name)
        for path, name in (
            (shopping_path, "shopping.db"),
            (account_path, "accounts.sqlite3"),
        )
        if not path.is_file()
    ]
    if not missing:
        return shopping_path, account_path

    from scripts.seed_demo_data import seed_demo_data

    if len(missing) == 2:
        try:
            seed_demo_data(shopping_path, account_path)
        except FileExistsError:
            if not shopping_path.is_file() or not account_path.is_file():
                raise
        return shopping_path, account_path

    with tempfile.TemporaryDirectory(prefix="shopwise-demo-") as staging:
        staged_shopping = Path(staging) / "shopping.db"
        staged_accounts = Path(staging) / "accounts.sqlite3"
        seed_demo_data(staged_shopping, staged_accounts)
        for destination, name in missing:
            staged_source = (
                staged_shopping if name == "shopping.db" else staged_accounts
            )
            _copy_if_missing(staged_source, destination)

    return shopping_path, account_path
