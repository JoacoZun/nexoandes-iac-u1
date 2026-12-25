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
  # ET: MIME multipart para cloud-init. Parte 1 = plantilla oficial sin cambios;
  # parte 2 = corrección de permisos del venv publicada en 0.1.2 (ver files/).
  boundary = "NEXOANDES-ET-INTEGRATION-BOUNDARY"
  multipart = join("\n", [
    "Content-Type: multipart/mixed; boundary=\"${local.boundary}\"",
    "MIME-Version: 1.0",
    "",
    "--${local.boundary}",
    "Content-Type: text/x-shellscript; charset=\"utf-8\"",
    "MIME-Version: 1.0",
    "Content-Disposition: attachment; filename=\"part-001-portal-et.sh\"",
    "",
    trimsuffix(local.rendered, "\n"),
    "--${local.boundary}",
    "Content-Type: text/x-shellscript; charset=\"utf-8\"",
    "MIME-Version: 1.0",
    "Content-Disposition: attachment; filename=\"part-002-et-venv-permissions.sh\"",
    "",
    trimsuffix(file(local.fix_path), "\n"),
    "--${local.boundary}--",
    "",
  ])
  user_data    = var.package == "et" ? local.multipart : local.rendered
  encoded_gzip = base64gzip(local.user_data)
  gzip_bytes   = length(local.encoded_gzip) * 3 / 4 - (endswith(local.encoded_gzip, "==") ? 2 : endswith(local.encoded_gzip, "=") ? 1 : 0)
}
