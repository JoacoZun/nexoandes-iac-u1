locals {
  # Paquetes docentes conservados byte a byte. "u3" = base recuperable (0.1.2);
  # "et" = versión del Examen Transversal (1.0.0).
  packages = {
    u3 = { template = "user_data_u3.sh.tpl", sha256 = "afff06ef9956693922e8b3ea052be8a99bb3b6cdc8dbcde83f90b1259bf4b1e6", version = "0.1.2" }
    et = { template = "user_data_et.sh.tpl", sha256 = "b3582fa67759a7b1d5a751e62f562d39d402a3bc8790bffe69b8cb9938574e84", version = "1.0.0" }
  }
  selected      = local.packages[var.package]
  template_path = "${path.module}/../../templates/${local.selected.template}"
  fix_path      = "${path.module}/files/et_venv_permissions.sh"
  config_b64    = base64encode(jsonencode(var.config))
  rendered      = templatefile(local.template_path, { portal_config_b64 = local.config_b64 })
  # ET: script único de cloud-init (mismo formato que U3). INC-ET-002: cloud-init 26.2 de la AMI
  # corrompe el texto no ASCII de partes MIME sin Content-Transfer-Encoding (corregido aguas
  # arriba en #7102), y base64 por parte supera 16 KiB. El envoltorio escribe con heredoc entre
  # comillas (sin expansión) la plantilla renderizada byte a byte (parte 1) y la corrección de
  # permisos 0.1.2 (parte 2), y las ejecuta en ese orden como root.
  bootstrap_dir = "/var/lib/nexoandes-bootstrap"
  delimiter_1   = "NEXOANDES_ET_PART_001_EOF"
  delimiter_2   = "NEXOANDES_ET_PART_002_EOF"
  fix_script    = file(local.fix_path)
  wrapper = join("", [
    join("\n", [
      "#!/bin/bash",
      "# NexoAndes ET: envoltorio de integración (script único, como U3).",
      "# Parte 1 = plantilla docente ET 1.0.0 renderizada sin cambios; parte 2 = permisos del venv (0.1.2).",
      "set -euo pipefail",
      "umask 077",
      "install -d -m 0700 ${local.bootstrap_dir}",
      "cat >${local.bootstrap_dir}/part-001-portal-et.sh <<'${local.delimiter_1}'",
    ]),
    "\n", local.rendered, "${local.delimiter_1}\n",
    "cat >${local.bootstrap_dir}/part-002-et-venv-permissions.sh <<'${local.delimiter_2}'\n",
    local.fix_script, "${local.delimiter_2}\n",
    join("\n", [
      "chmod 0700 ${local.bootstrap_dir}/part-001-portal-et.sh ${local.bootstrap_dir}/part-002-et-venv-permissions.sh",
      "${local.bootstrap_dir}/part-001-portal-et.sh",
      "${local.bootstrap_dir}/part-002-et-venv-permissions.sh",
      "",
    ]),
  ])
  user_data    = var.package == "et" ? local.wrapper : local.rendered
  encoded_gzip = base64gzip(local.user_data)
  gzip_bytes   = length(local.encoded_gzip) * 3 / 4 - (endswith(local.encoded_gzip, "==") ? 2 : endswith(local.encoded_gzip, "=") ? 1 : 0)
}
