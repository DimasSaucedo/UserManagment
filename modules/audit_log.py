"""
Módulo de auditoría.
Registra todas las acciones realizadas en un archivo local.
"""

import os
import csv
import getpass
import platform
from datetime import datetime
from pathlib import Path


LOG_DIR = Path("logs")
LOG_FILE = LOG_DIR / "audit.log"
CSV_FILE = LOG_DIR / "audit.csv"


class AuditLog:
    """Registro de auditoría de todas las acciones de gestión de usuarios."""

    def __init__(self):
        LOG_DIR.mkdir(exist_ok=True)
        self._executor = getpass.getuser()
        self._hostname = platform.node()
        self._init_csv()

    def _init_csv(self):
        """Crea el CSV con encabezados si no existe."""
        if not CSV_FILE.exists():
            with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "FECHA", "HORA", "EJECUTOR", "EQUIPO_ORIGEN",
                    "SERVIDOR_DESTINO", "ACCION", "USUARIO_OBJETIVO", "RESULTADO"
                ])

    def log(self, action: str, server: str, target_user: str, result: str):
        """Registra una acción en el log y CSV."""
        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")
        timestamp = now.strftime("%Y-%m-%d %H:%M:%S")

        # Truncar resultado largo para el log
        result_short = result[:200].replace("\n", " ").strip() if result else ""

        # ─── Archivo de texto ────────────────────
        log_line = (
            f"[{timestamp}] "
            f"EJECUTOR={self._executor}@{self._hostname} | "
            f"SERVIDOR={server} | "
            f"ACCION={action} | "
            f"USUARIO={target_user} | "
            f"RESULTADO={result_short}\n"
        )

        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(log_line)

        # ─── CSV ─────────────────────────────────
        with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                date_str, time_str,
                self._executor, self._hostname,
                server, action, target_user,
                result_short
            ])

    def show_recent_logs(self, cli, lines: int = 30):
        """Muestra los últimos N registros del log."""
        cli.section_header("REGISTRO DE AUDITORÍA")

        if not LOG_FILE.exists():
            cli.warning("No hay registros de auditoría todavía.")
            input("\n  Presiona Enter para continuar...")
            return

        with open(LOG_FILE, "r", encoding="utf-8") as f:
            all_lines = f.readlines()

        recent = all_lines[-lines:] if len(all_lines) > lines else all_lines

        print(f"\n  Mostrando últimos {len(recent)} registros de {LOG_FILE}\n")
        for line in recent:
            print(f"  {line.rstrip()}")

        print(f"\n  Log completo en: {LOG_FILE.resolve()}")
        print(f"  CSV exportable en: {CSV_FILE.resolve()}")
        input("\n  Presiona Enter para continuar...")

    def get_log_path(self) -> str:
        return str(LOG_FILE.resolve())

    def get_csv_path(self) -> str:
        return str(CSV_FILE.resolve())
