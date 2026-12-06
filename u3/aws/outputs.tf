output "endpoint" { value = module.infrastructure.endpoint }
output "ids" { value = module.infrastructure.ids }
output "controller" { value = module.infrastructure.controller }
output "coordination" { value = module.infrastructure.coordination }
output "bootstrap" {
  description = "Solo hashes y tamaño; no publica payload ni token."
  value       = module.infrastructure.bootstrap_summary
}
output "context" {
  value = { stage = var.stage, state_key = "u3/${var.course}/${format("a%03d", var.x)}/aws/terraform.tfstate", state_bucket = var.state_bucket_name, course_basis = "c50 equivalencia asumida" }
}
