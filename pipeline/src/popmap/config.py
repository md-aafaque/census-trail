"""Where pipeline data lives.

Data never goes in the code repo or a synced folder. Its root comes from the POP_MAP_DATA
environment variable or an explicit --data-dir.
"""

import os
from pathlib import Path

DATA_ENV_VAR = "POP_MAP_DATA"


class ConfigError(RuntimeError):
    """The pipeline is not configured correctly."""


def resolve_data_root(explicit: Path | None = None) -> Path:
    """Return the data root (explicit path, else $POP_MAP_DATA). It must already exist."""
    raw = str(explicit) if explicit is not None else os.environ.get(DATA_ENV_VAR, "")
    if not raw.strip():
        raise ConfigError(f"No data folder: set {DATA_ENV_VAR} or pass --data-dir.")
    root = Path(raw).expanduser().resolve()
    if not root.is_dir():
        raise ConfigError(f"Data folder does not exist: {root}")
    return root


def raw_dir(root: Path, source_id: str) -> Path:
    """Folder holding a source's untouched downloads and its manifest."""
    return root / "raw" / source_id


def staged_dir(root: Path, source_id: str) -> Path:
    """Folder holding a source's parsed tables (rebuilt from raw on every run)."""
    return root / "staged" / source_id


def reports_dir(root: Path, source_id: str) -> Path:
    """Folder holding validation reports for a source."""
    return root / "reports" / source_id
