"""
Módulo de snapshot.
Extrae /etc/passwd y /etc/group de uno o más servidores y exporta a CSV.
"""

import csv
from datetime import datetime
from pathlib import Path


def extract_and_export(servers, conn_manager, output_dir="reports") -> tuple[bool, str]:
    """
    Se conecta a cada servidor, lee passwd y group, exporta a CSV.
    Retorna (ok, mensaje).
    """
    Path(output_dir).mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"{output_dir}/SOX_snapshot_{timestamp}.csv"

    rows = []
    errors = []

    for server in servers:
        conn, error = conn_manager.connect(server)
        if error:
            errors.append(f"{server}: {error}")
            continue

        try:
            # Leer /etc/passwd
            ec1, passwd_out, _ = conn.execute("cat /etc/passwd")
            # Leer /etc/group
            ec2, group_out, _  = conn.execute("cat /etc/group")

            if ec1 == 0:
                for line in passwd_out.strip().split("\n"):
                    parts = line.split(":")
                    if len(parts) < 7:
                        continue
                    rows.append({
                        "FECHA"      : datetime.now().strftime("%Y-%m-%d"),
                        "SERVIDOR"   : server,
                        "FUENTE"     : "passwd",
                        "USUARIO"    : parts[0],
                        "UID"        : parts[2],
                        "GID"        : parts[3],
                        "DESCRIPCION": parts[4],
                        "HOME"       : parts[5],
                        "SHELL"      : parts[6],
                        "GRUPOS"     : "",
                        "MIEMBROS"   : "",
                    })

            if ec2 == 0:
                for line in group_out.strip().split("\n"):
                    parts = line.split(":")
                    if len(parts) < 4:
                        continue
                    rows.append({
                        "FECHA"      : datetime.now().strftime("%Y-%m-%d"),
                        "SERVIDOR"   : server,
                        "FUENTE"     : "group",
                        "USUARIO"    : "",
                        "UID"        : "",
                        "GID"        : parts[2],
                        "DESCRIPCION": "",
                        "HOME"       : "",
                        "SHELL"      : "",
                        "GRUPOS"     : parts[0],
                        "MIEMBROS"   : parts[3],
                    })
        finally:
            conn.close()

    if not rows:
        return False, f"No se pudo extraer información. Errores: {errors}"

    fields = ["FECHA","SERVIDOR","FUENTE","USUARIO","UID","GID",
              "DESCRIPCION","HOME","SHELL","GRUPOS","MIEMBROS"]

    with open(output_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    msg = f"{len(rows)} registros exportados → {output_file}"
    if errors:
        msg += f"  |  Errores en: {', '.join(errors)}"

    return True, msg