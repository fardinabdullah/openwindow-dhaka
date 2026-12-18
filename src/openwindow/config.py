"""Load YAML settings from the configs/ folder."""

from pathlib import Path
from typing import Any

import yaml

CONFIG_DIR = Path(__file__).resolve().parents[2] / "configs"


def load_config(name: str, config_dir: Path = CONFIG_DIR) -> dict[str, Any]:
    """Read ``configs/<name>.yaml`` and return it as a dictionary."""
    path = config_dir / f"{name}.yaml"
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)
