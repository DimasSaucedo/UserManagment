"""
Módulo de inventario de servidores.
Lee/escribe config/servers.json con servidores y grupos.
"""

import json
from pathlib import Path
from typing import List, Optional, Dict

CONFIG_DIR = Path("config")
SERVERS_FILE = CONFIG_DIR / "servers.json"


DEFAULT_INVENTORY = {
    "servers": [],
    "groups": {}
}

EXAMPLE_INVENTORY = {
    "servers": [
        {
            "host": "srv-linux-01",
            "description": "Servidor Linux producción 01",
            "os": "linux",
            "port": 22,
            "group": "prod-linux"
        },
        {
            "host": "srv-linux-02",
            "description": "Servidor Linux producción 02",
            "os": "linux",
            "port": 22,
            "group": "prod-linux"
        },
        {
            "host": "srv-aix-01",
            "description": "Servidor AIX producción 01",
            "os": "aix",
            "port": 22,
            "group": "prod-aix"
        },
        {
            "host": "srv-dev-01",
            "description": "Servidor desarrollo",
            "os": "linux",
            "port": 22,
            "group": "dev"
        }
    ],
    "groups": {
        "prod-linux": ["srv-linux-01", "srv-linux-02"],
        "prod-aix": ["srv-aix-01"],
        "dev": ["srv-dev-01"],
        "all-prod": ["srv-linux-01", "srv-linux-02", "srv-aix-01"]
    }
}


class ServerInventory:
    """Gestión del inventario de servidores."""

    def __init__(self):
        CONFIG_DIR.mkdir(exist_ok=True)
        if not SERVERS_FILE.exists():
            self._save(EXAMPLE_INVENTORY)
        self._data = self._load()

    def _load(self) -> dict:
        try:
            with open(SERVERS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return DEFAULT_INVENTORY.copy()

    def _save(self, data: dict):
        with open(SERVERS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get_all_servers(self) -> List[str]:
        """Retorna lista de todos los hostnames."""
        return [s["host"] for s in self._data.get("servers", [])]

    def get_group_servers(self, group_name: str) -> List[str]:
        """Retorna servidores de un grupo específico."""
        groups = self._data.get("groups", {})
        return groups.get(group_name, [])

    def get_groups(self) -> Dict[str, List[str]]:
        """Retorna todos los grupos."""
        return self._data.get("groups", {})

    def get_server_info(self, host: str) -> Optional[dict]:
        """Retorna info de un servidor específico."""
        for s in self._data.get("servers", []):
            if s["host"] == host:
                return s
        return None

    def get_servers_by_os(self, os_type: str) -> List[str]:
        """Retorna servidores filtrados por tipo de OS."""
        return [s["host"] for s in self._data.get("servers", [])
                if s.get("os", "linux").lower() == os_type.lower()]

    def add_server(self, host: str, description: str = "", group: str = "",
                   os_type: str = "linux", port: int = 22):
        """Agrega un servidor al inventario."""
        servers = self._data.get("servers", [])

        # Evitar duplicados
        if any(s["host"] == host for s in servers):
            return

        servers.append({
            "host": host,
            "description": description,
            "os": os_type,
            "port": port,
            "group": group
        })
        self._data["servers"] = servers

        # Agregar al grupo si se especificó
        if group:
            groups = self._data.get("groups", {})
            if group not in groups:
                groups[group] = []
            if host not in groups[group]:
                groups[group].append(host)
            self._data["groups"] = groups

        self._save(self._data)

    def add_group(self, name: str, servers: List[str]):
        """Crea o actualiza un grupo."""
        groups = self._data.get("groups", {})
        groups[name] = servers
        self._data["groups"] = groups
        self._save(self._data)

    def remove_server(self, host: str):
        """Elimina un servidor del inventario y de sus grupos."""
        self._data["servers"] = [
            s for s in self._data.get("servers", []) if s["host"] != host
        ]
        for grp_name, grp_servers in self._data.get("groups", {}).items():
            self._data["groups"][grp_name] = [s for s in grp_servers if s != host]
        self._save(self._data)

    def get_inventory_path(self) -> str:
        return str(SERVERS_FILE.resolve())
