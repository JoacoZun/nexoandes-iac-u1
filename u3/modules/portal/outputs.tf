output "bootstrap" {
  value = {
    user_data_base64gzip = local.encoded_gzip
    compressed_bytes     = local.gzip_bytes
    rendered_sha256      = sha256(local.rendered)
    template_sha256      = filesha256(local.template_path)
    encoding             = "base64gzip_once"
    execution            = "not_executed"
  }
  precondition {
    condition     = filesha256(local.template_path) == "afff06ef9956693922e8b3ea052be8a99bb3b6cdc8dbcde83f90b1259bf4b1e6"
    error_message = "La plantilla docente cambió: no continuar sin revisar procedencia y contrato."
  }
  precondition {
    condition     = local.gzip_bytes > 0 && local.gzip_bytes < 16384
    error_message = "El user data gzip completo debe ocupar menos de 16384 bytes antes de base64."
  }
}
