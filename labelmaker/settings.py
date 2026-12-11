from __future__ import annotations

import json
import os
from pathlib import Path

APP_NAME = "VEGA Label Maker"


def settings_file() -> Path:
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home() / ".config"
    return base / APP_NAME / "settings.json"


def default_output_path() -> Path:
    return Path.home() / "Documents" / APP_NAME / "vega_label_data.csv"


def load_output_path() -> Path:
    try:
        data = json.loads(settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default_output_path()
    value = data.get("output_path") if isinstance(data, dict) else None
    if not isinstance(value, str) or not value:
        return default_output_path()
    return Path(value)


def save_output_path(path: Path) -> None:
    target = settings_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"output_path": str(path)}, indent=2), encoding="utf-8")
