"""Single configuration boundary for the local Shopwise application."""

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


def migrate_local_environment(root: Path = PROJECT_ROOT) -> Path:
    """Copy the old config once; never overwrite or print private settings."""
    target = root / "deploy" / ".env"
    target.parent.mkdir(exist_ok=True)
    old = root / "backend" / ".env"
    if target.exists() or target.is_symlink():
        if not target.is_file() or target.is_symlink():
            raise RuntimeError("Root .env must be a regular file.")
        return target
    source = old if old.is_file() else root / ".env"
    if not source.is_file():
        return target
    contents = source.read_bytes()
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return target
    with os.fdopen(fd, "wb") as f:
        f.write(contents)
    return target


def load_local_environment(root: Path = PROJECT_ROOT) -> Path:
    """Load secrets only in the trusted launcher, not the MCP subprocess."""
    path = migrate_local_environment(root)
    load_dotenv(path, override=False)
    return path
