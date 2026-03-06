from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


DEFAULT_LONGRUN_DIR = ".longrun"
DEFAULT_DB_RELATIVE_PATH = ".longrun_harness/state.db"


def default_db_path() -> Path:
    raw = os.getenv("LONGRUN_DB_PATH", DEFAULT_DB_RELATIVE_PATH)
    path = Path(raw)
    if path.is_absolute():
        return path
    return (Path.cwd() / path).resolve()


def load_yaml_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config at {path} must be a mapping")
    return data


def merge_config(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_config(result[key], value)
        else:
            result[key] = value
    return result


def default_project_config() -> dict[str, Any]:
    return {
        "auto_rollback_on_failure": True,
        "quality_gate_retries": 1,
        "quality_gate_timeout_s": 180,
        "quality_gate_commands": [],
        "webhook_timeout_s": 10,
    }

