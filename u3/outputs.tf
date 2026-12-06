output "identity" {
  value = local.identity
}

output "portal_config" {
  description = "Contrato no secreto; no demuestra despliegue ni permisos."
  value       = local.portal_config
}

output "bootstrap" {
  value = module.portal.bootstrap
}

output "contexts" {
  value = {
    aws = {
      network_cidr     = "10.${var.x}.0.0/16"
      subnet_cidrs     = ["10.${var.x}.10.0/24", "10.${var.x}.20.0/24"]
      future_state_key = "u3/${var.course}/${local.student}/aws/terraform.tfstate"
      backend_ready    = false
      resource_prefix  = local.name
    }
    azure = {
      inherited_root = "u2/azure"
      phase          = "U2"
      version        = "v1"
      changed        = false
      deployed       = false
      subnet_cidr    = "172.20.${var.x}.0/26"
      network_cidr   = "172.20.${var.x}.0/24"
    }
    coordination = {
      bucket = var.portal_settings.coord_bucket
      prefix = var.portal_settings.coord_prefix
      role   = "private_trial_coordination_not_terraform_backend"
    }
  }
}

output "readiness" {
  value = {
    cloud_enabled                = false
    resources_declared           = false
    deployment_pipeline_ready    = false
    teacher_trial_plan_approved  = false
    profile_permissions_verified = false
    coordination_ready           = false
    note                         = "Solo contratos y renderizado local; ningún output es evidencia cloud."
  }
}
