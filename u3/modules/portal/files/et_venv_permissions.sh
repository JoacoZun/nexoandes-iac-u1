#!/bin/bash
# Adaptación de integración del Examen Transversal (no forma parte del paquete docente).
# La plantilla ET 1.0.0 crea /opt/nexoandes/venv como root con umask 027 y omite la
# corrección publicada por el docente en U3 0.1.2. Sin ella, el usuario nexoandes no
# puede ejecutar venv/bin/python y systemd termina en 203/EXEC.
# Esta segunda parte de cloud-init se ejecuta DESPUÉS de la plantilla oficial y aplica
# únicamente las mismas dos líneas de 0.1.2; luego reinicia el servicio. No cambia la
# aplicación, la configuración, el token ni los permisos fuera del venv.
set -euo pipefail
chgrp -R nexoandes /opt/nexoandes/venv
chmod -R g+rX /opt/nexoandes/venv
systemctl reset-failed nexoandes-et.service || true
systemctl restart nexoandes-et.service
