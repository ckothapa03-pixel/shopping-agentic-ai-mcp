import logging
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from streamlit.errors import StreamlitSecretNotFoundError

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_GEMINI_TIMEOUT_SECONDS = 90
MIN_GEMINI_TIMEOUT_SECONDS = 5
MAX_GEMINI_TIMEOUT_SECONDS = 300


def gemini_api_key() -> str | None:
    load_dotenv(PROJECT_ROOT / ".env")
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        return api_key
    try:
        secret = st.secrets.get("GEMINI_API_KEY")
    except StreamlitSecretNotFoundError:
        return None
    return secret if isinstance(secret, str) and secret else None


def gemini_timeout_seconds() -> int:
    raw_timeout = os.getenv("GEMINI_TIMEOUT_SECONDS")
    if raw_timeout is None:
        return DEFAULT_GEMINI_TIMEOUT_SECONDS
    try:
        timeout = int(raw_timeout)
    except (TypeError, ValueError):
        logging.getLogger(__name__).warning(
            "Ignoring invalid GEMINI_TIMEOUT_SECONDS; using the default."
        )
        return DEFAULT_GEMINI_TIMEOUT_SECONDS
    if not MIN_GEMINI_TIMEOUT_SECONDS <= timeout <= MAX_GEMINI_TIMEOUT_SECONDS:
        logging.getLogger(__name__).warning(
            "GEMINI_TIMEOUT_SECONDS must be between %s and %s; using the default.",
            MIN_GEMINI_TIMEOUT_SECONDS,
            MAX_GEMINI_TIMEOUT_SECONDS,
        )
        return DEFAULT_GEMINI_TIMEOUT_SECONDS
    return timeout
