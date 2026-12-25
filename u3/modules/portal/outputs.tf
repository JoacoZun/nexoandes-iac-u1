output "bootstrap" {
  value = {
    user_data_base64gzip = local.encoded_gzip
    compressed_bytes     = local.gzip_bytes
    rendered_sha256      = sha256(local.rendered)
    template_sha256      = filesha256(local.template_path)
    package              = var.package
    package_version      = local.selected.version
    integration_fix      = var.package == "et" ? filesha256(local.fix_path) : null
    format               = var.package == "et" ? "shell_wrapper" : "shell_script"
    rendered_embedded    = var.package == "et" ? strcontains(local.user_data, "\n${local.rendered}${local.delimiter_1}\n") : true
    encoding             = "base64gzip_once"
    execution            = "not_executed"
  }
  precondition {
    condition     = filesha256(local.template_path) == local.selected.sha256
    error_message = "La plantilla docente cambió: no continuar sin revisar procedencia y contrato."
  }
  precondition {
    condition = var.package != "et" || (endswith(local.rendered, "\n") && endswith(local.fix_script, "\n") &&
      !strcontains(local.rendered, local.delimiter_1) && !strcontains(local.fix_script, local.delimiter_2) &&
    !strcontains(local.user_data, "Content-Type: multipart"))
    error_message = "Envoltorio ET: cada parte debe terminar en salto de línea y no contener su delimitador de heredoc."
  }
  precondition {
    condition     = local.gzip_bytes > 0 && local.gzip_bytes < 16384
    error_message = "El user data gzip completo debe ocupar menos de 16384 bytes antes de base64."
  }
}
