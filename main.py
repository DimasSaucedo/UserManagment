#!/usr/bin/env python3
"""Unix/AIX User Management CLI"""

import sys
import getpass
from modules.connection import SSHConnectionManager
from modules.user_actions import UserActions
from modules.audit_log import AuditLog
from modules.inventory import ServerInventory
from modules.settings import Settings
from modules.ui import CLI

_session_conn_manager = None

def get_session(cli, settings):
    global _session_conn_manager
    if _session_conn_manager is not None:
        return _session_conn_manager

    cli.clear_screen()
    cli.print_header()
    cli.print_banner()
    cli.section_header("INICIO DE SESIÓN SSH")

    default_user = settings.default_user or getpass.getuser()
    default_key  = settings.key_file or ""

    auth_user = input(f"  Usuario SSH [{default_user}]: ").strip() or default_user
    cli.info(f"  Usuario: {auth_user}")

    key_file  = None
    auth_pass = None

    if default_key:
        cli.dim(f"  Llave SSH configurada: {default_key}")
        use_key = input("  ¿Usar llave SSH? [S/n]: ").strip().lower() != 'n'
        if use_key:
            key_file = default_key
        else:
            auth_pass = getpass.getpass(f"  Contraseña SSH para '{auth_user}': ")
    else:
        cli.dim("  No hay llave SSH configurada en settings.json")
        use_key = input("  ¿Usar llave SSH? [s/N]: ").strip().lower() == 's'
        if use_key:
            key_file = input("  Ruta a llave privada: ").strip() or None
        if not key_file:
            auth_pass = getpass.getpass(f"  Contraseña SSH para '{auth_user}': ")

    sudo_default = settings.use_sudo
    sudo_str = "S/n" if sudo_default else "s/N"
    sudo_input = input(f"  ¿Usar sudo para comandos? [{sudo_str}]: ").strip().lower()
    use_sudo = sudo_default if sudo_input == "" else (sudo_input == 's')

    _session_conn_manager = SSHConnectionManager(
        auth_user=auth_user,
        auth_pass=auth_pass,
        key_file=key_file,
        use_sudo=use_sudo,
        timeout=settings.timeout,
        max_retries=1
    )

    cli.success(f"\n  ✓ Sesión configurada como '{auth_user}' (sudo={'sí' if use_sudo else 'no'})")
    input("  Presiona Enter para continuar...")
    return _session_conn_manager


def select_servers(cli, inventory):
    print()
    cli.info("  ¿En qué servidores deseas operar?")
    print("  [1] Servidor específico (hostname/IP)")
    print("  [2] Varios servidores (separados por coma)")
    print("  [3] Grupo del inventario")
    print("  [4] Volver")
    opt = input("\n  Opción: ").strip()

    if opt == "1":
        srv = input("  Hostname o IP: ").strip()
        return [srv] if srv else []
    elif opt == "2":
        raw = input("  Servidores (srv1,srv2,...): ").strip()
        return [s.strip() for s in raw.split(",") if s.strip()]
    elif opt == "3":
        cli.print_groups(inventory)
        grp = input("  Nombre del grupo: ").strip()
        servers = inventory.get_group_servers(grp)
        if not servers:
            cli.warning(f"  Grupo '{grp}' no encontrado.")
        return servers
    return []


def run_on_servers(servers, conn_manager, cli, audit, action_fn, action_name, username):
    results = []
    cli.separator()
    for server in servers:
        cli.info(f"\n  🔌 Conectando a {server}...")
        conn, error = conn_manager.connect(server)
        if error:
            cli.error(f"  ✗ {server}: {error}")
            audit.log(action_name, server, username, f"CONEXION_FALLIDA: {error}")
            results.append({"server": server, "status": "ERROR", "message": error})
            continue

        cli.success(f"  ✓ Conectado a {server}")
        actions = UserActions(conn, use_sudo=conn_manager.use_sudo)

        try:
            ok, msg = action_fn(actions, server)
            audit.log(action_name, server, username, msg)
            if ok:
                cli.success(f"  ✓ {msg}")
            else:
                cli.error(f"  ✗ {msg}")
            results.append({"server": server, "status": "OK" if ok else "ERROR", "message": msg})
        except Exception as e:
            cli.error(f"  ✗ Error inesperado: {e}")
            audit.log("ERROR", server, username, str(e))
            results.append({"server": server, "status": "ERROR", "message": str(e)})
        finally:
            conn.close()

    cli.print_summary(results)
    input("\n  Presiona Enter para continuar...")


def run_interactive(cli, audit, inventory, settings):
    conn_manager = get_session(cli, settings)

    while True:
        cli.clear_screen()
        choice = cli.main_menu(conn_manager.auth_user)

        if choice == "0":
            cli.clear_screen()
            cli.info("  Cerrando sesión... ¡Hasta luego!\n")
            break
        elif choice == "1":
            do_unlock(cli, audit, inventory, conn_manager)
        elif choice == "2":
            do_passwd(cli, audit, inventory, conn_manager)
        elif choice == "3":
            do_create_user(cli, audit, inventory, conn_manager)
        elif choice == "4":
            do_modify_groups(cli, audit, inventory, conn_manager)
        elif choice == "5":
            do_user_status(cli, audit, inventory, conn_manager)
        elif choice == "6":
            do_manage_inventory(cli, inventory)
        elif choice == "7":
            audit.show_recent_logs(cli)
        elif choice == "8":
            do_sox_snapshot(cli, inventory, conn_manager)
        else:
            cli.warning("  Opción no válida.")
            input("  Presiona Enter para continuar...")


def do_unlock(cli, audit, inventory, conn_manager):
    cli.clear_screen()
    cli.section_header("DESBLOQUEAR USUARIO")
    servers = select_servers(cli, inventory)
    if not servers:
        return
    raw = input("\n  Usuario(s) a desbloquear (separados por coma): ").strip()
    usernames = [u.strip() for u in raw.split(",") if u.strip()]
    if not usernames:
        return
    for username in usernames:
        cli.info(f"\n  ── Procesando usuario: {username}")
        run_on_servers(servers, conn_manager, cli, audit,
                       lambda a, s, u=username: a.unlock_user(u), "DESBLOQUEO", username)


def do_passwd(cli, audit, inventory, conn_manager):
    cli.clear_screen()
    cli.section_header("CAMBIAR CONTRASEÑA")
    servers = select_servers(cli, inventory)
    if not servers:
        return
    username = input("\n  Usuario: ").strip()
    if not username:
        return
    while True:
        new_pass = getpass.getpass("  Nueva contraseña (mín. 8 caracteres): ")
        if len(new_pass) < 8:
            cli.warning("  Contraseña muy corta.")
            continue
        confirm = getpass.getpass("  Confirmar contraseña: ")
        if new_pass != confirm:
            cli.warning("  Las contraseñas no coinciden, intenta de nuevo.")
            continue
        break
    run_on_servers(servers, conn_manager, cli, audit,
                   lambda a, s: a.change_password(username, new_pass), "CAMBIO_PASSWD", username)


def do_create_user(cli, audit, inventory, conn_manager):
    cli.clear_screen()
    cli.section_header("CREAR USUARIO(S)")
    servers = select_servers(cli, inventory)
    if not servers:
        return

    print()
    cli.info("  Tipo de cuenta:")
    print("  [1] Usuario final  (contraseña mín. 15 chars, expira 30 días, cambia en 1er login)")
    print("  [2] Cuenta de servicio  (contraseña mín. 30 chars, no expira, no se puede cambiar)")
    account_type = input("\n  Opción: ").strip()
    if account_type not in ("1", "2"):
        cli.warning("  Opción inválida.")
        return
    is_service = (account_type == "2")

    raw_users = input("\n  Nombre(s) de usuario (separados por coma): ").strip()
    usernames = [u.strip() for u in raw_users.split(",") if u.strip()]
    if not usernames:
        cli.warning("  No se ingresaron usuarios.")
        return

    groups = input("  Grupos adicionales para todos (Enter para ninguno): ").strip()
    shell  = input("  Shell [/bin/bash]: ").strip() or "/bin/bash"

    min_len = 30 if is_service else 15
    tipo_str = "servicio" if is_service else "usuario final"

    for username in usernames:
        cli.info(f"\n  ── Configurando {tipo_str}: {username}")
        comment = input(f"  Descripción/Nombre completo de '{username}': ").strip()

        cli.dim(f"  Contraseña mínima: {min_len} caracteres")
        while True:
            password = getpass.getpass(f"  Contraseña para '{username}': ")
            if len(password) < min_len:
                cli.warning(f"  Contraseña muy corta (mín. {min_len} caracteres).")
                continue
            confirm = getpass.getpass("  Confirmar contraseña: ")
            if password != confirm:
                cli.warning("  Las contraseñas no coinciden.")
                continue
            break

        policy = {"is_service": is_service}

        run_on_servers(
            servers, conn_manager, cli, audit,
            lambda a, s, u=username, p=password, c=comment, pol=policy: a.create_user(
                username=u, password=p, groups=groups,
                home_dir=f"/home/{u}", shell=shell, comment=c, policy=pol
            ),
            "CREACION_USUARIO", username
        )


def do_modify_groups(cli, audit, inventory, conn_manager):
    cli.clear_screen()
    cli.section_header("MODIFICAR GRUPOS")
    servers = select_servers(cli, inventory)
    if not servers:
        return
    raw = input("\n  Usuario(s) (separados por coma): ").strip()
    usernames = [u.strip() for u in raw.split(",") if u.strip()]
    if not usernames:
        return
    print("\n  [1] Agregar a grupos")
    print("  [2] Quitar de grupos")
    opt    = input("  Opción: ").strip()
    groups = input("  Grupos (separados por coma): ").strip()
    for username in usernames:
        cli.info(f"\n  ── Procesando usuario: {username}")
        if opt == "1":
            run_on_servers(servers, conn_manager, cli, audit,
                           lambda a, s, u=username: a.add_to_groups(u, groups), "AGREGAR_GRUPOS", username)
        elif opt == "2":
            run_on_servers(servers, conn_manager, cli, audit,
                           lambda a, s, u=username: a.remove_from_groups(u, groups), "QUITAR_GRUPOS", username)


def do_user_status(cli, audit, inventory, conn_manager):
    cli.clear_screen()
    cli.section_header("ESTADO DE USUARIO(S)")
    servers = select_servers(cli, inventory)
    if not servers:
        return
    raw = input("\n  Usuario(s) a consultar (separados por coma): ").strip()
    usernames = [u.strip() for u in raw.split(",") if u.strip()]
    if not usernames:
        return
    for username in usernames:
        cli.info(f"\n  ── Estado de: {username}")
        run_on_servers(servers, conn_manager, cli, audit,
                       lambda a, s, u=username: a.get_user_status(u), "CONSULTA_ESTADO", username)


def do_manage_inventory(cli, inventory):
    cli.clear_screen()
    cli.section_header("GESTIÓN DE INVENTARIO")
    cli.print_inventory(inventory)
    print("\n  [1] Agregar servidor")
    print("  [2] Agregar grupo")
    print("  [3] Eliminar servidor")
    print("  [4] Volver")
    opt = input("\n  Opción: ").strip()
    if opt == "1":
        host    = input("  Hostname/IP: ").strip()
        desc    = input("  Descripción: ").strip()
        group   = input("  Grupo (opcional): ").strip()
        os_type = input("  SO [linux/aix]: ").strip() or "linux"
        port    = input("  Puerto SSH [22]: ").strip() or "22"
        inventory.add_server(host, desc, group, os_type, int(port))
        cli.success("  ✓ Servidor agregado.")
    elif opt == "2":
        name = input("  Nombre del grupo: ").strip()
        raw  = input("  Servidores (separados por coma): ").strip()
        srvs = [s.strip() for s in raw.split(",") if s.strip()]
        inventory.add_group(name, srvs)
        cli.success("  ✓ Grupo creado.")
    elif opt == "3":
        host = input("  Hostname/IP a eliminar: ").strip()
        inventory.remove_server(host)
        cli.success("  ✓ Servidor eliminado.")
    input("\n  Presiona Enter para continuar...")

def do_sox_snapshot(cli, inventory, conn_manager):
    cli.clear_screen()
    cli.section_header("SNAPSHOT SOX — PASSWD Y GROUP")
    servers = select_servers(cli, inventory)
    if not servers:
        return

    cli.info(f"\n  Extrayendo /etc/passwd y /etc/group de {len(servers)} servidor(es)...")
    cli.separator()

    from modules.snapshot import extract_and_export
    ok, msg = extract_and_export(servers, conn_manager)

    if ok:
        cli.success(f"\n  ✓ {msg}")
    else:
        cli.error(f"\n  ✗ {msg}")

    input("\n  Presiona Enter para continuar...")

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Unix/AIX User Management Tool")
    parser.add_argument("--list-servers", action="store_true")
    args = parser.parse_args()

    cli       = CLI()
    audit     = AuditLog()
    inventory = ServerInventory()
    settings  = Settings()

    if args.list_servers:
        cli.print_inventory(inventory)
        sys.exit(0)

    run_interactive(cli, audit, inventory, settings)


if __name__ == "__main__":
    main()
