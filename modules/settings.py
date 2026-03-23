"""
Módulo de configuración.
Lee config/settings.json con los datos de conexión SSH por defecto.
"""

import json
import getpass
from pathlib import Path

SETTINGS_FILE = Path("config/settings.json")

DEFAULT_SETTINGS = {
    "ssh": {
        "default_user": "",
        "default_port": 22,
        "use_sudo": True,
        "timeout": 30,
        "key_file": ""
    }
}


class Settings:
    """Lee y provee la configuración global de la herramienta."""

    def __init__(self):
        self._data = self._load()

    def _load(self) -> dict:
        if not SETTINGS_FILE.exists():
            # Crear archivo con valores por defecto si no existe
            SETTINGS_FILE.parent.mkdir(exist_ok=True)
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_SETTINGS, f, indent=2)
            return DEFAULT_SETTINGS.copy()
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return DEFAULT_SETTINGS.copy()

    @property
    def default_user(self) -> str:
        return self._data["ssh"].get("default_user", "") or getpass.getuser()

    @property
    def default_port(self) -> int:
        return int(self._data["ssh"].get("default_port", 22))

    @property
    def use_sudo(self) -> bool:
        return bool(self._data["ssh"].get("use_sudo", True))

    @property
    def timeout(self) -> int:
        return int(self._data["ssh"].get("timeout", 30))

    @property
    def key_file(self) -> str:
        return self._data["ssh"].get("key_file", "").strip()

    def save(self):
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def set_default_user(self, user: str):
        self._data["ssh"]["default_user"] = user
        self.save()

    def set_key_file(self, path: str):
        self._data["ssh"]["key_file"] = path
        self.save()

    def get_settings_path(self) -> str:
        return str(SETTINGS_FILE.resolve())
