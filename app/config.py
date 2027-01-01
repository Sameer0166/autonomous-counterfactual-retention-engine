"""Runtime settings: environment variables first, then Streamlit secrets. No secrets live in source."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def get_setting(key: str, default: str = "") -> str:
    value = os.getenv(key)
    if value is not None and value.strip():
        return value.strip()
    # Only consult st.secrets inside a Streamlit process; the API and CLI tools stay independent of it.
    st = sys.modules.get("streamlit")
    if st is not None:
        try:
            if key in st.secrets and st.secrets[key] is not None:
                return str(st.secrets[key]).strip()
        except Exception:  # no secrets.toml on this machine
            return default
    return default


def get_int(key: str, default: int) -> int:
    try:
        return int(get_setting(key, str(default)))
    except ValueError:
        return default


def get_bool(key: str, default: bool = False) -> bool:
    return get_setting(key, str(default)).lower() in {"1", "true", "yes", "on"}


def get_list(key: str, default: str = "") -> list[str]:
    return [item.strip().lower() for item in get_setting(key, default).split(",") if item.strip()]
