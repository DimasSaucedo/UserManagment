"""
Módulo de conexión SSH con Paramiko.
Soporta autenticación por contraseña y llave privada.
"""

import paramiko
import socket
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional, Tuple, List, Callable


class SSHConnectionManager:
    """Gestiona conexiones SSH a servidores Unix/AIX."""

    def __init__(
        self,
        auth_user: str,
        auth_pass: Optional[str] = None,
        key_file: Optional[str] = None,
        port: int = 22,
        timeout: int = 30,
        use_sudo: bool = False,
        max_retries: int = 1
    ):
        self.auth_user_value = auth_user
        self.auth_pass = auth_pass
        self.key_file = key_file
        self.port = port
        self.timeout = timeout
        self.use_sudo = use_sudo
        self.max_retries = max_retries  # 1 = nunca reintentar (evita bloqueo de cuenta)

    @property
    def auth_user(self) -> str:
        return self.auth_user_value

    def connect(self, hostname: str) -> Tuple[Optional["SSHConnection"], Optional[str]]:
        """
        Establece conexión SSH a un servidor.
        Retorna (SSHConnection, None) en éxito o (None, error_msg) en fallo.
        """
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        try:
            connect_kwargs = {
                "hostname": hostname,
                "port": self.port,
                "username": self.auth_user,
                "timeout": self.timeout,
                "allow_agent": True,
                "look_for_keys": True,
            }

            if self.key_file:
                # Autenticación con llave privada
                try:
                    key = paramiko.RSAKey.from_private_key_file(self.key_file)
                    connect_kwargs["pkey"] = key
                    connect_kwargs["look_for_keys"] = False
                    connect_kwargs["allow_agent"] = False
                except paramiko.ssh_exception.PasswordRequiredException:
                    passphrase = input(f"  Passphrase para llave {self.key_file}: ")
                    key = paramiko.RSAKey.from_private_key_file(self.key_file, password=passphrase)
                    connect_kwargs["pkey"] = key
                except Exception:
                    # Intentar otros tipos de llave (Ed25519, ECDSA, DSS)
                    for key_class in [paramiko.Ed25519Key, paramiko.ECDSAKey, paramiko.DSSKey]:
                        try:
                            key = key_class.from_private_key_file(self.key_file)
                            connect_kwargs["pkey"] = key
                            break
                        except Exception:
                            continue

            elif self.auth_pass:
                connect_kwargs["password"] = self.auth_pass
                connect_kwargs["look_for_keys"] = False
                connect_kwargs["allow_agent"] = False

            client.connect(**connect_kwargs)
            return SSHConnection(client, hostname, self.use_sudo), None

        except paramiko.AuthenticationException:
            return None, "Autenticación fallida. Verifica usuario/contraseña/llave."
        except paramiko.SSHException as e:
            return None, f"Error SSH: {e}"
        except socket.timeout:
            return None, f"Timeout al conectar (>{self.timeout}s)"
        except socket.gaierror:
            return None, f"No se puede resolver hostname '{hostname}'"
        except ConnectionRefusedError:
            return None, f"Conexión rechazada en puerto {self.port}"
        except Exception as e:
            return None, f"Error de conexión: {e}"

    def execute_parallel(
        self,
        servers: List[str],
        action_fn: Callable,
        max_workers: int = 10
    ) -> List[dict]:
        """Ejecuta acciones en múltiples servidores en paralelo."""
        results = []
        lock = threading.Lock()

        def worker(server):
            conn, error = self.connect(server)
            if error:
                with lock:
                    results.append({"server": server, "status": "ERROR", "message": error})
                return
            try:
                actions_obj = __import__("modules.user_actions", fromlist=["UserActions"])
                from modules.user_actions import UserActions
                actions = UserActions(conn, use_sudo=self.use_sudo)
                result = action_fn(actions, server)
                with lock:
                    results.append(result)
            finally:
                conn.close()

        with ThreadPoolExecutor(max_workers=min(max_workers, len(servers))) as executor:
            futures = {executor.submit(worker, srv): srv for srv in servers}
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    server = futures[future]
                    with lock:
                        results.append({"server": server, "status": "ERROR", "message": str(e)})

        return results


class SSHConnection:
    """Wrapper sobre un cliente SSH de Paramiko."""

    def __init__(self, client: paramiko.SSHClient, hostname: str, use_sudo: bool = False):
        self.client = client
        self.hostname = hostname
        self.use_sudo = use_sudo
        self._sudo_pass = None

    def execute(self, command: str, sudo: bool = False, input_data: str = None) -> Tuple[int, str, str]:
        """
        Ejecuta un comando remoto.
        Retorna (exit_code, stdout, stderr).
        """
        if sudo or self.use_sudo:
            command = f"sudo -S {command}"

        try:
            stdin, stdout, stderr = self.client.exec_command(command, timeout=60)

            if input_data:
                stdin.write(input_data)
                stdin.flush()

            # Para sudo con contraseña
            if (sudo or self.use_sudo) and self._sudo_pass:
                stdin.write(self._sudo_pass + "\n")
                stdin.flush()

            stdin.channel.shutdown_write()

            exit_code = stdout.channel.recv_exit_status()
            out = stdout.read().decode("utf-8", errors="replace").strip()
            err = stderr.read().decode("utf-8", errors="replace").strip()

            return exit_code, out, err

        except Exception as e:
            return 1, "", str(e)

    def execute_interactive(self, command: str, responses: dict) -> Tuple[int, str]:
        """
        Ejecuta un comando interactivo (como passwd) enviando respuestas automáticas.
        responses: {"prompt_substring": "respuesta\n"}
        """
        try:
            channel = self.client.invoke_shell()
            channel.settimeout(10)

            full_output = ""
            channel.send(command + "\n")

            import time
            time.sleep(0.5)

            for _ in range(20):
                if channel.recv_ready():
                    chunk = channel.recv(4096).decode("utf-8", errors="replace")
                    full_output += chunk

                    for prompt, response in responses.items():
                        if prompt.lower() in chunk.lower():
                            channel.send(response)
                            time.sleep(0.3)
                            break

                if channel.exit_status_ready():
                    break
                time.sleep(0.3)

            exit_code = channel.recv_exit_status() if channel.exit_status_ready() else 0
            channel.close()
            return exit_code, full_output

        except Exception as e:
            return 1, str(e)

    def set_sudo_password(self, password: str):
        """Almacena contraseña para sudo."""
        self._sudo_pass = password

    def get_os_type(self) -> str:
        """Detecta si es Linux o AIX."""
        exit_code, out, _ = self.execute("uname -s")
        if exit_code == 0:
            return out.strip().lower()
        return "linux"

    def close(self):
        """Cierra la conexión SSH."""
        try:
            self.client.close()
        except Exception:
            pass
