provider "aws" {
  region              = var.deployment.region
  allowed_account_ids = [var.deployment.account_id]
}

module "infrastructure" {
  source                      = "./modules/infrastructure"
  x                           = var.x
  course                      = var.course
  build_ref                   = var.build_ref
  app_version                 = var.app_version
  stage                       = var.stage
  deployment                  = var.deployment
  capacity                    = var.capacity
  health                      = var.health
  cpu_policy                  = var.cpu_policy
  portal_limits               = var.portal_limits
  coordination_bucket         = var.coordination_bucket
  state_bucket_name           = var.state_bucket_name
  instance_profile_name       = var.instance_profile_name
  asg_service_linked_role_arn = var.asg_service_linked_role_arn
  other_ec2_count             = var.other_ec2_count
  authorization               = var.authorization
  release                     = var.release
  x_ratified                  = true # Asignación X=8 ya ratificada; no concede permisos cloud.
}
