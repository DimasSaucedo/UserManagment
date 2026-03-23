# Unix/AIX User Management Tool

Herramienta CLI en Python para gestión de usuarios en servidores Unix/AIX vía SSH.

---

## Requisitos

- **Python 3.8+**
- Windows 10/11 (también funciona en Linux/Mac)
- Conectividad SSH a los servidores destino
- Usuario con permisos `sudo` en los servidores

---

## Instalación

```bash
# 1. Descomprimir el proyecto
cd unix-mgmt

# 2. Crear entorno virtual
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/Mac

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Ejecutar
python main.py
```

---

## Configuración inicial

### `config/settings.json` — Cuenta SSH por defecto

```json
{
  "ssh": {
    "default_user": "tu_usuario",
    "default_port": 22,
    "use_sudo": true,
    "timeout": 30,
    "key_file": ""
  }
}
```

- `default_user` → cuenta con la que se conecta a los servidores
- `use_sudo` → debe ser `true` para ejecutar comandos privilegiados
- `key_file` → ruta a llave privada SSH (dejar vacío para usar contraseña)

### `config/servers.json` — Inventario de servidores

```json
{
  "servers": [
    {
      "host": "10.10.0.1",
      "description": "Servidor Linux producción 01",
      "os": "linux",
      "port": 22,
      "group": "prod-linux",
      "auth": "password"
    }
  ],
  "groups": {
    "prod-linux": ["10.10.0.1"]
  }
}
```

- `os` → `"linux"` o `"aix"`
- `auth` → `"password"` o `"key"`
- Los grupos permiten operar en varios servidores a la vez

---

## Inicio de sesión

Al ejecutar `python main.py` la herramienta pide las credenciales SSH **una sola vez**
y las mantiene en memoria durante toda la sesión. No vuelve a pedirlas entre opciones.

```
Usuario SSH [tu_usuario]:
Contraseña SSH para 'tu_usuario':
¿Usar sudo para comandos? [S/n]:
```

> **Importante:** Cada servidor se intenta conectar **una sola vez**. Si falla, continúa
> con el siguiente sin reintentar. Esto evita bloquear la cuenta de administrador.

---

## Menú principal

```
[1] Desbloquear usuario
[2] Cambiar contraseña
[3] Crear usuario(s)
[4] Modificar grupos
[5] Ver estado de usuario(s)
[6] Gestionar inventario
[7] Ver log de auditoría
[8] Snapshot SOX (passwd + group)
[0] Salir
```

---

## Opciones del menú

### [1] Desbloquear usuario

- Acepta uno o varios usuarios separados por coma
- Selección de servidores: individual, lista o grupo del inventario
- En Linux usa `usermod -U` y `passwd -u`
- En AIX usa `chuser account_locked=false`
- Elimina fecha de expiración si existe (`chage -E -1`)

### [2] Cambiar contraseña

- Contraseña mínima de 8 caracteres
- Detecta automáticamente si la cuenta es de **servicio** o **usuario final**
  consultando el campo `Minimum number of days` en `chage -l`
- Re-aplica la política correspondiente después del cambio:
  - **Servicio** → `chage -M 99999 -m 99999 -d -1` (no expira, no puede cambiar)
  - **Final** → `chage -M 30 -m 0 -W 7 -d 0` (expira 30 días, cambia en primer login)
- Desbloquea la cuenta automáticamente si estaba bloqueada

### [3] Crear usuario(s)

Pregunta el tipo de cuenta antes de crear:

**Usuario final:**
- Contraseña mínima: **15 caracteres**
- Expira cada **30 días**
- Debe cambiar contraseña en el **primer login**
- Puede cambiar su propia contraseña

**Cuenta de servicio:**
- Contraseña mínima: **30 caracteres**
- **No expira**
- **No puede cambiar** su contraseña
- Ideal para procesos automáticos y aplicaciones

Características comunes:
- Acepta varios usuarios separados por coma
- Grupos adicionales configurables (se agregan con `usermod -aG`)
- Shell configurable (default: `/bin/bash`)
- Home creado automáticamente (`useradd -m` / `mkuser`)
- Descripción/comentario por usuario

### [4] Modificar grupos

- Acepta uno o varios usuarios separados por coma
- Opciones: agregar o quitar de grupos
- En Linux: `usermod -aG` para agregar, `gpasswd -d` para quitar
- En AIX: `chgrpmem -m +` para agregar, `chgrpmem -m -` para quitar

### [5] Ver estado de usuario(s)

- Acepta uno o varios usuarios separados por coma
- En múltiples servidores a la vez
- Muestra:
  - UID, GID e identidad completa (`id`)
  - Estado de la cuenta (Activo / BLOQUEADO / Sin contraseña)
  - Política de contraseña (`chage -l`)
  - Grupos a los que pertenece
  - Home y shell desde `/etc/passwd`

### [6] Gestionar inventario

- Agregar servidores con host, descripción, OS, puerto y grupo
- Crear grupos de servidores para operaciones masivas
- Eliminar servidores del inventario
- Los cambios se guardan en `config/servers.json`

### [7] Ver log de auditoría

- Muestra los últimos 30 registros del log de texto
- Indica la ruta del archivo de log y CSV
- El log se crea automáticamente si no existe

### [8] Snapshot SOX (passwd + group)

- Se conecta a los servidores seleccionados
- Lee `/etc/passwd` y `/etc/group` (lectura sin permisos especiales)
- Exporta toda la información a un CSV en `reports/`
- Nombre del archivo: `SOX_snapshot_YYYYMMDD_HHMMSS.csv`

**Columnas del reporte:**

| Columna | Descripción |
|---|---|
| FECHA | Fecha de extracción |
| SERVIDOR | IP o hostname del servidor |
| FUENTE | `passwd` o `group` |
| USUARIO | Nombre de usuario (filas passwd) |
| UID | ID de usuario |
| GID | ID de grupo primario |
| DESCRIPCION | Campo GECOS / comentario |
| HOME | Directorio home |
| SHELL | Shell asignado |
| GRUPOS | Nombre del grupo (filas group) |
| MIEMBROS | Miembros del grupo separados por coma |

> Los grupos primarios (mismo nombre que el usuario) aparecen en el reporte.
> Esto es correcto para SOX — entre más información mejor para los auditores.

---

## Auditoría

Todas las acciones quedan registradas automáticamente en:

| Archivo | Formato | Uso |
|---|---|---|
| `logs/audit.log` | Texto plano | Revisión rápida |
| `logs/audit.csv` | CSV (Excel) | Reportes y filtros |

**Ejemplo de registro:**
```
[2026-03-21 10:32:45] EJECUTOR=admin@LAPTOP-01 | SERVIDOR=10.10.0.1 | ACCION=CREACION_USUARIO | USUARIO=jperez | RESULTADO=Usuario 'jperez' creado correctamente.
```

**Acciones registradas:**
- `CREACION_USUARIO`
- `ELIMINACION_USUARIO`
- `DESBLOQUEO`
- `BLOQUEO`
- `CAMBIO_PASSWD`
- `AGREGAR_GRUPOS`
- `QUITAR_GRUPOS`
- `CONSULTA_ESTADO`
- `CONEXION_FALLIDA`
- `ERROR`

> Los archivos de log se pueden borrar cuando se desee. La app los recrea
> automáticamente con los encabezados correctos en la siguiente ejecución.

---

## Compatibilidad de comandos

| Acción | Linux | AIX |
|---|---|---|
| Desbloquear | `usermod -U` / `passwd -u` | `chuser account_locked=false` |
| Bloquear | `usermod -L` | `chuser account_locked=true` |
| Cambiar contraseña | `chpasswd` | `chpasswd` / `passwd` |
| Crear usuario | `useradd -m` | `mkuser` |
| Eliminar usuario | `userdel` | `rmuser` |
| Agregar grupo | `usermod -aG` | `chgrpmem -m +` |
| Quitar grupo | `gpasswd -d` | `chgrpmem -m -` |
| Estado usuario | `passwd -S` + `chage -l` | `lsuser -a` |
| Política contraseña | `chage` | `chuser` + `pwdadm` |

---

## Estructura del proyecto

```
unix-mgmt/
├── main.py                 ← Punto de entrada y lógica del menú
├── requirements.txt        ← Dependencias Python (paramiko, cryptography)
├── README.md
├── config/
│   ├── settings.json       ← Configuración SSH por defecto
│   └── servers.json        ← Inventario de servidores y grupos
├── logs/
│   ├── audit.log           ← Log de auditoría en texto
│   └── audit.csv           ← Log de auditoría en CSV (Excel)
├── reports/
│   └── SOX_snapshot_*.csv  ← Reportes SOX generados
└── modules/
    ├── __init__.py
    ├── connection.py       ← Conexión SSH con Paramiko (1 intento por servidor)
    ├── user_actions.py     ← Todas las operaciones de usuario
    ├── audit_log.py        ← Registro de auditoría TXT y CSV
    ├── inventory.py        ← Gestión del inventario de servidores
    ├── settings.py         ← Lectura de config/settings.json
    ├── snapshot.py         ← Extracción SOX de passwd y group
    └── ui.py               ← Interfaz CLI con colores y menús
```

---

## Notas importantes

- La herramienta **nunca reintenta** una conexión fallida para evitar bloquear la cuenta administradora en los servidores
- El usuario SSH debe tener permisos `sudo` para ejecutar `chage`, `usermod`, `useradd`, `passwd` y comandos relacionados
- En AIX, los comandos equivalentes son `mkuser`, `chuser`, `lsuser`, `pwdadm` y `chgrpmem`
- El reporte SOX lee `/etc/passwd` y `/etc/group` directamente — no depende de `auditd` ni de logs del sistema operativo
