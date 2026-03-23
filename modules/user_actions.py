"""
Módulo de acciones de usuario.
Compatible con Linux y AIX.
Incluye políticas diferenciadas: usuario final vs cuenta de servicio.
"""

from typing import Tuple, Optional, Dict
from modules.connection import SSHConnection


class UserActions:
    def __init__(self, conn: SSHConnection, use_sudo: bool = False):
        self.conn = conn
        self.use_sudo = use_sudo
        self._os_type = None

    @property
    def os_type(self) -> str:
        if self._os_type is None:
            self._os_type = self.conn.get_os_type()
        return self._os_type

    def _run(self, command: str, input_data: str = None) -> Tuple[int, str, str]:
        return self.conn.execute(command, sudo=self.use_sudo, input_data=input_data)

    def detect_account_type(self, username: str) -> str:
        if "aix" in self.os_type:
            ec, out, _ = self._run(f"lsuser -a maxage {username}")
            if ec == 0 and "maxage=0" in out:
                return "service"
            return "final"
        else:
            ec, out, _ = self._run(f"chage -l {username}")
            if ec == 0:
                for line in out.split("\n"):
                    if "minimum" in line.lower():
                        import re
                        match = re.search(r'\d+', line)
                        if match:
                            days = int(match.group())
                            return "service" if days >= 99999 else "final"
            return "final"

    # ── DESBLOQUEAR ──────────────────────────────────────────
    def unlock_user(self, username: str) -> Tuple[bool, str]:
        username = username.strip()

        if "aix" in self.os_type:
            cmd = f"chuser account_locked=false {username}"
            exit_code, out, err = self._run(cmd)
            if exit_code == 0:
                self._run(f"chuser unsuccessful_login_count=0 {username}")
                return True, f"Usuario '{username}' desbloqueado correctamente."
            return False, f"Error al desbloquear '{username}': {err}"

        # Linux
        cmd = f"usermod -U {username}"
        exit_code, out, err = self._run(cmd)
        if exit_code == 0:
            self._run(f"chage -E -1 {username}")
            account_type = self.detect_account_type(username)
            self._apply_policy(username, is_service=(account_type == "service"))
            return True, f"Usuario '{username}' desbloqueado correctamente."

        # Fallback Linux
        exit_code2, _, err2 = self._run(f"passwd -u {username}")
        if exit_code2 == 0:
            self._run(f"chage -E -1 {username}")
            account_type = self.detect_account_type(username)
            self._apply_policy(username, is_service=(account_type == "service"))
            return True, f"Usuario '{username}' desbloqueado correctamente."

        return False, f"Error al desbloquear '{username}': {err2 or err}"

    # ── BLOQUEAR ─────────────────────────────────────────────
    def lock_user(self, username: str) -> Tuple[bool, str]:
        username = username.strip()
        cmd = f"chuser account_locked=true {username}" if "aix" in self.os_type else f"usermod -L {username}"
        exit_code, _, err = self._run(cmd)
        if exit_code == 0:
            return True, f"Usuario '{username}' bloqueado correctamente."
        return False, f"Error al bloquear '{username}': {err}"

    # ── CAMBIAR CONTRASEÑA ────────────────────────────────────
    def change_password(self, username: str, new_password: str) -> Tuple[bool, str]:
        username = username.strip()

        if "aix" in self.os_type:
            # AIX: passwd interactivo enviando la contraseña dos veces
            input_data = f"{new_password}\n{new_password}\n"
            exit_code, _, err = self.conn.execute(
                f"passwd {username}", sudo=self.use_sudo, input_data=input_data
            )
        else:
            input_data = f"{username}:{new_password}\n"
            exit_code, _, err = self._run("chpasswd", input_data=input_data)
            if exit_code != 0:
                exit_code, _, err = self._run(
                    f"echo '{new_password}' | passwd --stdin {username}"
                )

        if exit_code != 0:
            return False, f"Error al cambiar contraseña de '{username}': {err}"

        # Detectar tipo de cuenta y re-aplicar política
        account_type = self.detect_account_type(username)
        self._apply_policy(username, is_service=(account_type == "service"))

        # Desbloquear si estaba bloqueado
        self.unlock_user(username)

        tipo = "servicio" if account_type == "service" else "final"
        return True, f"Contraseña de '{username}' cambiada ({tipo}), política re-aplicada y usuario desbloqueado."

    # ── CREAR USUARIO ─────────────────────────────────────────
    def create_user(
        self,
        username: str,
        password: Optional[str] = None,
        groups: Optional[str] = None,
        home_dir: Optional[str] = None,
        shell: str = "/bin/bash",
        uid: Optional[str] = None,
        comment: Optional[str] = None,
        policy: Optional[Dict] = None
    ) -> Tuple[bool, str]:
        username = username.strip()
        policy = policy or {}
        is_service = policy.get("is_service", False)

        # Verificar si ya existe
        exit_code, _, _ = self.conn.execute(f"id {username}")
        if exit_code == 0:
            return False, f"El usuario '{username}' ya existe en este servidor."

        if "aix" in self.os_type:
            cmd = "/usr/sbin/useradd"
            if uid:
                cmd += f" -u {uid}"
            if home_dir:
                cmd += f" -d {home_dir}"
            else:
                cmd += " -m"
            if shell:
                cmd += f" -s {shell}"
            if comment:
                cmd += f" -c '{comment}'"
            if groups:
                group_list = [g.strip() for g in groups.split(",") if g.strip()]
                cmd += f" -G {','.join(group_list)}"
            cmd += f" {username}"

            exit_code, _, err = self._run(cmd)
            if exit_code != 0:
                return False, f"Error al crear usuario '{username}': {err}"

            # Habilitar login remoto en AIX
            self._run(f"chuser rlogin=true {username}")

        else:
            cmd = "useradd -m"
            if uid:
                cmd += f" -u {uid}"
            if home_dir:
                cmd += f" -d {home_dir}"
            if shell:
                cmd += f" -s {shell}"
            if comment:
                cmd += f" -c '{comment}'"
            if groups:
                group_list = [g.strip() for g in groups.split(",") if g.strip()]
                cmd += f" -G {','.join(group_list)}"
            cmd += f" {username}"

            exit_code, _, err = self._run(cmd)
            if exit_code != 0:
                return False, f"Error al crear usuario '{username}': {err}"

        # Establecer contraseña
        if password:
            ok, msg = self.change_password(username, password)
            if not ok:
                return True, f"Usuario '{username}' creado pero error en contraseña: {msg}"

        # Aplicar política según tipo de cuenta
        policy_msg = self._apply_policy(username, is_service)

        group_info = f" Grupos: {groups}." if groups else ""
        tipo = "servicio" if is_service else "final"
        return True, f"Usuario '{username}' ({tipo}) creado.{group_info} {policy_msg}"

    def _apply_policy(self, username: str, is_service: bool) -> str:
        """Aplica política de contraseña según tipo de cuenta."""
        if "aix" in self.os_type:
            return self._apply_policy_aix(username, is_service)
        return self._apply_policy_linux(username, is_service)

    def _apply_policy_linux(self, username: str, is_service: bool) -> str:
        msgs = []
        if is_service:
            ec, out, err = self._run(f"chage -M 99999 -m 99999 -d -1 {username}")
            print(f"  DEBUG policy ec={ec} err={err}")   # ← temporal
            msgs.append("Política: no expira, no puede cambiar contraseña.")
        else:
            ec, out, err = self._run(f"chage -M 30 -m 0 -W 7 -d 0 {username}")
            print(f"  DEBUG policy ec={ec} err={err}")   # ← temporal
            msgs.append("Política: expira en 30 días, debe cambiar contraseña en primer login.")
        return " ".join(msgs)

    def _apply_policy_aix(self, username: str, is_service: bool) -> str:
        if is_service:
            self._run(f"chuser maxage=0 minage=999 {username}")
            return "Política AIX: no expira, no puede cambiar contraseña."
        else:
            # maxage en semanas en AIX (4 semanas ≈ 30 días), pwdwarntime en días
            self._run(f"chuser maxage=4 minage=0 pwdwarntime=7 {username}")
            # Forzar cambio en primer login
            self._run(f"pwdadm -f ADMCHG {username}")
            return "Política AIX: expira en 4 semanas, debe cambiar en primer login."

    # ── ELIMINAR USUARIO ──────────────────────────────────────
    def delete_user(self, username: str, remove_home: bool = False) -> Tuple[bool, str]:
        username = username.strip()
        if "aix" in self.os_type:
            cmd = f"rmuser {username}"
        else:
            cmd = f"userdel{' -r' if remove_home else ''} {username}"
        exit_code, _, err = self._run(cmd)
        if exit_code == 0:
            return True, f"Usuario '{username}' eliminado correctamente."
        return False, f"Error al eliminar '{username}': {err}"

    # ── AGREGAR A GRUPOS ──────────────────────────────────────
    def add_to_groups(self, username: str, groups_str: str) -> Tuple[bool, str]:
        username = username.strip()
        groups = [g.strip() for g in groups_str.split(",") if g.strip()]
        if not groups:
            return False, "No se especificaron grupos."
        added, errors = [], []
        for group in groups:
            if "aix" in self.os_type:
                ec, _, err = self._run(f"chgrpmem -m + {username} {group}")
            else:
                ec, _, err = self._run(f"usermod -aG {group} {username}")
            if ec == 0:
                added.append(group)
            else:
                errors.append(f"{group}: {err}")
        if errors:
            return len(added) > 0, f"Agregados: {added}. Errores: {errors}"
        return True, f"Usuario '{username}' agregado a: {', '.join(added)}"

    # ── QUITAR DE GRUPOS ──────────────────────────────────────
    def remove_from_groups(self, username: str, groups_str: str) -> Tuple[bool, str]:
        username = username.strip()
        groups = [g.strip() for g in groups_str.split(",") if g.strip()]
        if not groups:
            return False, "No se especificaron grupos."
        removed, errors = [], []
        for group in groups:
            if "aix" in self.os_type:
                ec, _, err = self._run(f"chgrpmem -m - {username} {group}")
            else:
                ec, _, err = self._run(f"gpasswd -d {username} {group}")
            if ec == 0:
                removed.append(group)
            else:
                errors.append(f"{group}: {err}")
        if errors:
            return len(removed) > 0, f"Removidos: {removed}. Errores: {errors}"
        return True, f"Usuario '{username}' removido de: {', '.join(removed)}"

    # ── ESTADO DE USUARIO ─────────────────────────────────────
    def get_user_status(self, username: str) -> Tuple[bool, str]:
        username = username.strip()
        exit_code, out, _ = self.conn.execute(f"id {username}")
        if exit_code != 0:
            return False, f"Usuario '{username}' no existe en este servidor."

        lines = [f"\n  {'─'*52}", f"  Usuario : {username}", f"  ID info : {out}"]

        if "aix" in self.os_type:
            ec, out2, _ = self._run(f"lsuser -a account_locked unsuccessful_login_count maxage {username}")
            if ec == 0:
                lines.append(f"  AIX     : {out2}")
        else:
            ec, out2, _ = self._run(f"passwd -S {username}")
            if ec == 0:
                parts = out2.split()
                if len(parts) >= 2:
                    status_map = {"P": "✓ Activo", "L": "✗ BLOQUEADO", "NP": "⚠ Sin contraseña"}
                    lines.append(f"  Estado  : {status_map.get(parts[1], parts[1])}")
            ec3, out3, _ = self._run(f"chage -l {username}")
            if ec3 == 0:
                for line in out3.split("\n")[:5]:
                    lines.append(f"  {line.strip()}")

        ec4, out4, _ = self.conn.execute(f"groups {username}")
        if ec4 == 0:
            lines.append(f"  Grupos  : {out4.split(':')[-1].strip() if ':' in out4 else out4}")

        ec5, out5, _ = self.conn.execute(f"grep '^{username}:' /etc/passwd")
        if ec5 == 0:
            parts = out5.split(":")
            if len(parts) >= 7:
                lines.append(f"  Home    : {parts[5]}   Shell: {parts[6]}")

        lines.append(f"  {'─'*52}")
        return True, "\n".join(lines)

    # ── LISTAR USUARIOS ───────────────────────────────────────
    def list_users(self) -> Tuple[bool, str]:
        if "aix" in self.os_type:
            ec, out, err = self.conn.execute("lsuser -a id ALL")
        else:
            ec, out, err = self.conn.execute(
                "awk -F: '$3 >= 1000 && $3 < 65534 {print $1\" (UID:\"$3\") Home:\"$6}' /etc/passwd | sort"
            )
        if ec == 0:
            count = len(out.strip().split("\n")) if out.strip() else 0
            return True, f"\n  Usuarios ({count}):\n" + "\n".join(f"    {u}" for u in out.strip().split("\n"))
        return False, f"Error al listar usuarios: {err}"
