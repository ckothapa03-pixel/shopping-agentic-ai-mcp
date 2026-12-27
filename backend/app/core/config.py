"""Shared runtime configuration. The trusted launcher alone loads secrets."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


def migrate_local_environment(root: Path = PROJECT_ROOT) -> Path:
    """Keep existing deploy config; migrate a legacy config exactly once."""
    directory = root / "deploy"
    directory.mkdir(exist_ok=True)
    target = directory / ".env"
    if target.exists() or target.is_symlink():
        if not target.is_file() or target.is_symlink():
            raise RuntimeError("deploy/.env must be a regular file.")
        return target
    candidates = (root / ".env", root / "backend" / ".env")
    source = next((p for p in candidates if p.is_file()), None)
    contents = source.read_bytes() if source is not None else b""
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return target
    with os.fdopen(fd, "wb") as file:
        file.write(contents)
    return target


def load_local_environment(root: Path = PROJECT_ROOT) -> Path:
    path = migrate_local_environment(root)
    load_dotenv(path, override=False)
    return path


@dataclass(frozen=True)
class LocalPorts:
    api: int
    web: int


def local_ports(root: Path = PROJECT_ROOT) -> LocalPorts:
    path = migrate_local_environment(root)
    config = dotenv_values(path)

    def port(key: str, default: int) -> int:
        raw = os.environ.get(key, config.get(key, str(default)))
        try:
            value = int(raw)
        except (ValueError, TypeError) as error:
            raise ValueError(f"{key} must be a port number.") from error
        if not 1024 <= value <= 65535:
            raise ValueError(f"{key} must be between 1024 and 65535.")
        return value

    api = port("SHOPWISE_API_PORT", 8000)
    web = port("SHOPWISE_WEB_PORT", 4200)
    if api == web:
        raise ValueError("Backend and frontend ports must differ.")
    return LocalPorts(api, web)
