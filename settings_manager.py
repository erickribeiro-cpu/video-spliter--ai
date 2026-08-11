"""
Settings Manager module for Smart Video Splitter.
Loads and saves user preferences automatically into settings.json.
"""

import os
import json
from typing import Dict, Any

from config import get_base_dir, SETTINGS_FILE_NAME

DEFAULT_SETTINGS: Dict[str, Any] = {
    "output_dir": "",
    "mode": "parts",
    "parts_val": "2",
    "duration_val": "00:05:00",
    "custom_ffmpeg_dir": ""
}


def get_settings_file_path() -> str:
    """Returns path to settings.json in app directory."""
    return os.path.join(get_base_dir(), SETTINGS_FILE_NAME)


def load_settings() -> Dict[str, Any]:
    """Loads settings from settings.json. Returns default settings if file doesn't exist or is invalid."""
    file_path = get_settings_file_path()
    if not os.path.exists(file_path):
        return DEFAULT_SETTINGS.copy()

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Ensure all default keys exist
            settings = DEFAULT_SETTINGS.copy()
            settings.update(data)
            return settings
    except Exception as e:
        print(f"Aviso: Não foi possível carregar configurações ({e}). Usando padrões.")
        return DEFAULT_SETTINGS.copy()


def save_settings(settings: Dict[str, Any]) -> bool:
    """Saves settings dictionary to settings.json."""
    file_path = get_settings_file_path()
    try:
        current = load_settings()
        current.update(settings)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(current, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"Erro ao salvar configurações em {file_path}: {e}")
        return False
