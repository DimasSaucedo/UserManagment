"""
Módulo de interfaz CLI.
Maneja colores, menús y presentación de resultados.
"""

import os
import sys
import platform

# Detectar soporte de colores
def _supports_color():
    if platform.system() == "Windows":
        # Windows 10+ soporta ANSI en terminales modernas
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
            return True
        except Exception:
            return False
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()

USE_COLOR = _supports_color()


class Colors:
    RESET   = "\033[0m"   if USE_COLOR else ""
    BOLD    = "\033[1m"   if USE_COLOR else ""
    DIM     = "\033[2m"   if USE_COLOR else ""

    RED     = "\033[91m"  if USE_COLOR else ""
    GREEN   = "\033[92m"  if USE_COLOR else ""
    YELLOW  = "\033[93m"  if USE_COLOR else ""
    BLUE    = "\033[94m"  if USE_COLOR else ""
    MAGENTA = "\033[95m"  if USE_COLOR else ""
    CYAN    = "\033[96m"  if USE_COLOR else ""
    WHITE   = "\033[97m"  if USE_COLOR else ""
    GRAY    = "\033[90m"  if USE_COLOR else ""


C = Colors()

BANNER = r"""
  ██╗   ██╗███╗   ██╗██╗██╗  ██╗    ███╗   ███╗ ██████╗ ███╗   ███╗████████╗
  ██║   ██║████╗  ██║██║╚██╗██╔╝    ████╗ ████║██╔════╝ ████╗ ████║╚══██╔══╝
  ██║   ██║██╔██╗ ██║██║ ╚███╔╝     ██╔████╔██║██║  ███╗██╔████╔██║   ██║
  ██║   ██║██║╚██╗██║██║ ██╔██╗     ██║╚██╔╝██║██║   ██║██║╚██╔╝██║   ██║
  ╚██████╔╝██║ ╚████║██║██╔╝ ██╗    ██║ ╚═╝ ██║╚██████╔╝██║ ╚═╝ ██║   ██║
   ╚═════╝ ╚═╝  ╚═══╝╚═╝╚═╝  ╚═╝   ╚═╝     ╚═╝ ╚═════╝ ╚═╝     ╚═╝   ╚═╝
"""


class CLI:
    """Interfaz de línea de comandos con colores y menús."""

    def print_banner(self):
        print(f"{C.CYAN}{C.BOLD}{BANNER}{C.RESET}")
        print(f"  {C.GRAY}Unix/AIX User Management Tool  —  v1.0{C.RESET}")
        print(f"  {C.GRAY}Gestión de usuarios en servidores remotos vía SSH{C.RESET}\n")

    def clear_screen(self):
        """Limpia la pantalla en Windows y Linux/Mac."""
        import os
        os.system('cls' if os.name == 'nt' else 'clear')

    def print_header(self):
        print(f"\n{C.BLUE}{'═'*60}{C.RESET}")
        print(f"{C.BOLD}{C.WHITE}  Unix/AIX User Management Tool{C.RESET}")
        print(f"{C.BLUE}{'═'*60}{C.RESET}")

    def separator(self):
        print(f"{C.GRAY}  {'─'*56}{C.RESET}")

    def section_header(self, title: str):
        print(f"\n{C.BLUE}{'─'*60}{C.RESET}")
        print(f"{C.BOLD}{C.CYAN}  ▸ {title}{C.RESET}")
        print(f"{C.BLUE}{'─'*60}{C.RESET}")

    def success(self, msg: str):
        print(f"{C.GREEN}{msg}{C.RESET}")

    def error(self, msg: str):
        print(f"{C.RED}{msg}{C.RESET}")

    def warning(self, msg: str):
        print(f"{C.YELLOW}{msg}{C.RESET}")

    def info(self, msg: str):
        print(f"{C.CYAN}{msg}{C.RESET}")

    def dim(self, msg: str):
        print(f"{C.GRAY}{msg}{C.RESET}")

    def main_menu(self, auth_user: str = '') -> str:
        user_label = f"  sesión: {C.GREEN}{auth_user}{C.RESET}" if auth_user else ""
        print(f"\n{C.BOLD}{C.WHITE}  ┌─ MENÚ PRINCIPAL {'─'*30}┐{C.RESET}  {user_label}")
        print(f"{C.WHITE}  │{C.RESET}")
        options = [
            ("1", "🔓", "Desbloquear usuario",      C.GREEN),
            ("2", "🔑", "Cambiar contraseña",        C.YELLOW),
            ("3", "👤", "Crear usuario",             C.CYAN),
            ("4", "👥", "Modificar grupos",          C.MAGENTA),
            ("5", "🔍", "Ver estado de usuario",     C.BLUE),
            ("6", "🗂 ", "Gestionar inventario",      C.WHITE),
            ("7", "📋", "Ver log de auditoría",      C.GRAY),
            ("8", "📋", "Snapshot SOX (passwd + group)", C.YELLOW),
        ]
        for num, icon, label, color in options:
            print(f"{C.WHITE}  │{C.RESET}  {C.BOLD}[{num}]{C.RESET} {color}{icon} {label}{C.RESET}")

        print(f"{C.WHITE}  │{C.RESET}")
        print(f"{C.WHITE}  │{C.RESET}  {C.BOLD}[0]{C.RESET} {C.RED}✕ Salir{C.RESET}")
        print(f"{C.WHITE}  │{C.RESET}")
        print(f"{C.BOLD}{C.WHITE}  └{'─'*56}┘{C.RESET}")

        return input(f"\n  {C.BOLD}Selecciona una opción:{C.RESET} ").strip()

    def print_inventory(self, inventory):
        self.section_header("INVENTARIO DE SERVIDORES")
        servers = inventory._data.get("servers", [])
        groups = inventory._data.get("groups", {})

        if not servers:
            self.warning("  No hay servidores en el inventario.")
        else:
            print(f"\n  {C.BOLD}{'HOST':<25} {'OS':<8} {'PUERTO':<8} {'GRUPO':<20} DESCRIPCIÓN{C.RESET}")
            print(f"  {'─'*80}")
            for s in servers:
                os_color = C.YELLOW if s.get("os") == "aix" else C.CYAN
                print(
                    f"  {C.WHITE}{s['host']:<25}{C.RESET} "
                    f"{os_color}{s.get('os','linux'):<8}{C.RESET} "
                    f"{s.get('port', 22):<8} "
                    f"{C.GRAY}{s.get('group',''):<20}{C.RESET} "
                    f"{s.get('description','')}"
                )

        if groups:
            print(f"\n  {C.BOLD}GRUPOS DEFINIDOS:{C.RESET}")
            for grp, srvs in groups.items():
                print(f"  {C.MAGENTA}  {grp:<20}{C.RESET} → {', '.join(srvs)}")

        print(f"\n  {C.GRAY}Archivo: {inventory.get_inventory_path()}{C.RESET}")

    def print_groups(self, inventory):
        groups = inventory.get_groups()
        if groups:
            print(f"\n  {C.BOLD}Grupos disponibles:{C.RESET}")
            for grp, srvs in groups.items():
                print(f"    {C.MAGENTA}{grp}{C.RESET} ({len(srvs)} servidores)")
        else:
            self.warning("  No hay grupos definidos en el inventario.")

    def print_summary(self, results: list):
        if not results:
            return

        ok = sum(1 for r in results if r.get("status") == "OK")
        err = sum(1 for r in results if r.get("status") == "ERROR")
        skipped = len(results) - ok - err

        self.separator()
        print(f"\n  {C.BOLD}RESUMEN:{C.RESET}")
        print(f"  Total servidores: {len(results)}")
        if ok:
            print(f"  {C.GREEN}✓ Exitosos:  {ok}{C.RESET}")
        if err:
            print(f"  {C.RED}✗ Con error: {err}{C.RESET}")
        if skipped:
            print(f"  {C.YELLOW}⚠ Omitidos:  {skipped}{C.RESET}")
        self.separator()
