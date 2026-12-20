locals {
  student  = format("a%03d", var.x)
  name     = "na-u3-${var.course}-${local.student}"
  asg_name = var.release.asg_generation == "" ? "${local.name}-aws-asg" : "${local.name}-aws-asg-${var.release.asg_generation}"
  enabled  = var.stage == "portal"
  contract = {
    name         = "${local.name}-aws"
    tags         = { proyecto = "NexoAndes", fase = "U3", alumno = local.student, curso = var.course, proveedor = "aws" }
    vpc_cidr     = "10.${var.x}.0.0/16"
    subnet_cidrs = ["10.${var.x}.10.0/24", "10.${var.x}.20.0/24"]
    health_path  = "/health"
  }
}

module "portal" {
  source  = "../../../modules/portal"
  package = var.release.portal_package
  config = {
    student             = local.student
    course              = var.course
    x                   = var.x
    build               = var.build_ref
    app_version         = var.app_version
    account_id          = var.deployment.account_id
    aws_region          = var.deployment.region
    asg_name            = local.asg_name
    target_group_arn    = aws_lb_target_group.portal.arn
    coord_bucket        = var.coordination_bucket
    coord_prefix        = "${local.name}/control"
    instance_limit      = 6
    replacement_reserve = var.capacity.replacement_reserve
    max_load_seconds    = var.portal_limits.max_load_seconds
    max_cpu_percent     = var.portal_limits.max_cpu_percent
    max_workers         = var.portal_limits.max_workers
  }
}
