output "endpoint" { value = { url = "http://${aws_lb.portal.dns_name}", dns_name = aws_lb.portal.dns_name } }
output "ids" {
  value = { vpc_id = aws_vpc.portal.id, subnet_ids = [for s in aws_subnet.public : s.id], alb_arn = aws_lb.portal.arn, target_group_arn = aws_lb_target_group.portal.arn, asg_name = local.asg_name, launch_template_id = aws_launch_template.portal.id, launch_template_version = aws_launch_template.portal.latest_version }
}
output "controller" {
  value = { kind = "ASG_target_tracking_and_ELB_health", enabled = local.enabled, policy_arn = try(aws_autoscaling_policy.cpu[0].arn, null), desired_capacity_owner = "ASG_policy_after_creation", instance_refresh = var.release.replacement == "instance_refresh", replacement = var.release.replacement, portal_package = var.release.portal_package, service_linked_role_verified = var.asg_service_linked_role_arn, service_linked_role_passed_to_api = false, minimum = var.capacity.minimum, initial = var.capacity.initial, maximum = var.capacity.maximum, reserve = var.capacity.replacement_reserve, planned_inventory_upper_bound = var.other_ec2_count + var.capacity.maximum + var.capacity.replacement_reserve, observed_state = null }
}
output "coordination" {
  value = { bucket = var.coordination_bucket, bucket_created_by = "pipeline CLI after approval (SCP denies GetBucketObjectLockConfiguration)", prefix = "${local.name}/control", operator_key = "${local.name}/control/operator.json", token_managed_by_terraform = false }
}
output "bootstrap_summary" {
  value = { template_sha256 = module.portal.bootstrap.template_sha256, rendered_sha256 = module.portal.bootstrap.rendered_sha256, compressed_bytes = module.portal.bootstrap.compressed_bytes, build = var.build_ref, app_version = var.app_version, package = module.portal.bootstrap.package, package_version = module.portal.bootstrap.package_version, format = module.portal.bootstrap.format, integration_fix_sha256 = module.portal.bootstrap.integration_fix }
}
