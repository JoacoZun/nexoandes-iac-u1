locals {
  student = format("a%03d", var.x)
  name    = "na-u3-${var.course}-${local.student}"
  identity = {
    x            = var.x
    student      = local.student
    course       = var.course
    course_basis = "equivalencia asumida con sección; c50 heredado del proyecto"
  }
  portal_config = merge(var.portal_settings, {
    student        = local.student
    course         = var.course
    x              = var.x
    build          = var.build_ref
    app_version    = var.app_version
    instance_limit = 6
  })
}

# Composición pura derivada del diseño U2, sin importar roots, providers o state U2.
module "portal" {
  source  = "./modules/portal"
  config  = local.portal_config
  package = var.portal_package
}
