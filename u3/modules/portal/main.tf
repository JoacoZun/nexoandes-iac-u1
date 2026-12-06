locals {
  template_path = "${path.module}/../../templates/user_data_u3.sh.tpl"
  config_b64    = base64encode(jsonencode(var.config))
  rendered      = templatefile(local.template_path, { portal_config_b64 = local.config_b64 })
  encoded_gzip  = base64gzip(local.rendered)
  gzip_bytes    = length(local.encoded_gzip) * 3 / 4 - (endswith(local.encoded_gzip, "==") ? 2 : endswith(local.encoded_gzip, "=") ? 1 : 0)
}
