mock_provider "aws" {
  override_during = plan
  mock_resource "aws_lb_target_group" {
    defaults = { arn = "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/synthetic/0000000000000000", arn_suffix = "targetgroup/synthetic/0000000000000000" }
  }
  mock_resource "aws_lb" {
    defaults = { arn = "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/synthetic/0000000000000000", arn_suffix = "app/synthetic/0000000000000000", dns_name = "synthetic.invalid" }
  }
  mock_resource "aws_cloudwatch_metric_alarm" {
    defaults = { arn = "arn:aws:cloudwatch:us-east-1:000000000000:alarm:synthetic" }
  }
  mock_resource "aws_launch_template" { defaults = { id = "lt-00000000000000000", latest_version = 1 } }
}
override_resource {
  target          = aws_subnet.public["0"]
  override_during = plan
  values          = { id = "subnet-00000000000000001" }
}
override_resource {
  target          = aws_subnet.public["1"]
  override_during = plan
  values          = { id = "subnet-00000000000000002" }
}
variables {
  asg_service_linked_role_arn = "arn:aws:iam::000000000000:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling"
  stage                       = "dependencies"
  build_ref                   = "synthetic-offline"
  app_version                 = "v1"
  coordination_bucket         = "synthetic-na-u3-c50-a008-control"
  state_bucket_name           = "synthetic-u3-state"
  instance_profile_name       = "LabInstanceProfile"
  other_ec2_count             = 0
  x_ratified                  = true
  deployment = {
    account_id = "000000000000", region = "us-east-1", availability_zones = ["us-east-1a", "us-east-1b"],
    ami_id     = "ami-00000000000000000", instance_type = "t3.micro", root_device_name = "/dev/sda1", root_volume_gib = 8, allowed_http_cidrs = ["192.0.2.0/24"]
  }
  capacity      = { minimum = 2, initial = 2, maximum = 3, replacement_reserve = 2, warmup_seconds = 120 }
  health        = { grace_seconds = 300, deregistration_seconds = 30 }
  cpu_policy    = { target_percent = 25, detailed_monitoring = true }
  portal_limits = { max_load_seconds = 60, max_cpu_percent = 30, max_workers = 1 }
  authorization = { teacher_reference = "SYNTHETIC-NOT-APPROVED", permissions_verified = true, inventory_verified = true, operator_token_prepared = false }
}
run "dependencies_do_not_launch_instances" {
  command = plan
  module { source = "./modules/infrastructure" }
  assert {
    condition     = length(aws_autoscaling_group.portal) == 0 && length(aws_autoscaling_policy.cpu) == 0 && !output.controller.enabled
    error_message = "Dependencias no deben iniciar ASG ni una policy."
  }
  assert {
    condition     = aws_s3_bucket_public_access_block.coordination.bucket != var.state_bucket_name && aws_s3_bucket_public_access_block.coordination.block_public_acls && aws_s3_bucket_public_access_block.coordination.block_public_policy && aws_s3_bucket_public_access_block.coordination.ignore_public_acls && aws_s3_bucket_public_access_block.coordination.restrict_public_buckets && one(one(aws_s3_bucket_server_side_encryption_configuration.coordination.rule).apply_server_side_encryption_by_default).sse_algorithm == "AES256"
    error_message = "Bucket privado cifrado separado de state, sin eliminación forzada."
  }
  assert {
    condition     = aws_vpc.portal.cidr_block == "10.8.0.0/16" && length(aws_subnet.public) == 2 && aws_route.internet.destination_cidr_block == "0.0.0.0/0" && length(aws_lb.portal.subnets) == 2
    error_message = "Reutilizar la topología U2 en U3 independiente."
  }
  assert {
    condition     = aws_launch_template.portal.iam_instance_profile[0].name == "LabInstanceProfile" && aws_launch_template.portal.metadata_options[0].http_tokens == "required" && output.bootstrap_summary.compressed_bytes < 16384 && module.portal.bootstrap.encoding == "base64gzip_once"
    error_message = "Perfil configurable, IMDSv2 y bootstrap gzip intacto."
  }
}
run "portal_cpu_scaling_and_elb_remediation" {
  command = plan
  module { source = "./modules/infrastructure" }
  variables {
    stage         = "portal"
    authorization = { teacher_reference = "SYNTHETIC-NOT-APPROVED", permissions_verified = true, inventory_verified = true, operator_token_prepared = true }
  }
  assert {
    condition     = aws_autoscaling_group.portal[0].desired_capacity == 2 && aws_autoscaling_group.portal[0].min_size == 2 && aws_autoscaling_group.portal[0].max_size == 3 && aws_autoscaling_group.portal[0].health_check_type == "ELB" && aws_autoscaling_group.portal[0].health_check_grace_period == 300 && aws_lb_target_group.portal.health_check[0].path == "/health" && aws_lb_target_group.portal.health_check[0].matcher == "200" && length(aws_autoscaling_group.portal[0].instance_refresh) == 0
    error_message = "Remediación ELB, base y máximo, sin Instance Refresh."
  }
  assert {
    condition     = aws_autoscaling_policy.cpu[0].policy_type == "TargetTrackingScaling" && aws_autoscaling_policy.cpu[0].target_tracking_configuration[0].predefined_metric_specification[0].predefined_metric_type == "ASGAverageCPUUtilization" && !aws_autoscaling_policy.cpu[0].target_tracking_configuration[0].disable_scale_in && aws_autoscaling_policy.cpu[0].target_tracking_configuration[0].target_value == 25
    error_message = "Target tracking CPU con scale-in habilitado."
  }
  assert {
    condition     = contains(aws_autoscaling_group.portal[0].enabled_metrics, "GroupDesiredCapacity") && aws_launch_template.portal.monitoring[0].enabled && aws_cloudwatch_metric_alarm.unhealthy.treat_missing_data == "missing" && length(jsondecode(aws_cloudwatch_dashboard.portal.dashboard_body).widgets) == 7
    error_message = "Panel, métricas, detección y datos ausentes explícitos."
  }
}
run "missing_token_prevents_asg" {
  command = plan
  module { source = "./modules/infrastructure" }
  variables { stage = "portal" }
  expect_failures = [aws_autoscaling_group.portal]
}
run "missing_authorization_prevents_network" {
  command = plan
  module { source = "./modules/infrastructure" }
  variables {
    authorization = { teacher_reference = "", permissions_verified = false, inventory_verified = false, operator_token_prepared = false }
  }
  expect_failures = [aws_vpc.portal]
}
run "global_capacity_budget_rejected" {
  command = plan
  module { source = "./modules/infrastructure" }
  variables { other_ec2_count = 2 }
  expect_failures = [var.other_ec2_count]
}
run "coordination_cannot_use_state_bucket" {
  command = plan
  module { source = "./modules/infrastructure" }
  variables { state_bucket_name = "synthetic-na-u3-c50-a008-control" }
  expect_failures = [var.state_bucket_name]
}
run "et_instance_refresh_target_40" {
  command = plan
  module { source = "./modules/infrastructure" }
  variables {
    stage         = "portal"
    app_version   = "et"
    release       = { portal_package = "et", replacement = "instance_refresh", asg_generation = "" }
    cpu_policy    = { target_percent = 40, detailed_monitoring = true }
    portal_limits = { max_load_seconds = 600, max_cpu_percent = 90, max_workers = 2 }
    authorization = { teacher_reference = "SYNTHETIC-NOT-APPROVED", permissions_verified = true, inventory_verified = true, operator_token_prepared = true }
  }
  assert {
    condition     = aws_autoscaling_group.portal[0].name == "na-u3-c50-a008-aws-asg" && one(aws_autoscaling_group.portal[0].instance_refresh).strategy == "Rolling" && one(one(aws_autoscaling_group.portal[0].instance_refresh).preferences).min_healthy_percentage == 100 && one(one(aws_autoscaling_group.portal[0].instance_refresh).preferences).max_healthy_percentage == 166 && one(one(aws_autoscaling_group.portal[0].instance_refresh).preferences).auto_rollback
    error_message = "Reemplazo heredado: Instance Refresh Rolling con 100 % sano, margen 166 % y retorno automático, mismo ASG."
  }
  assert {
    condition     = aws_autoscaling_policy.cpu[0].target_tracking_configuration[0].target_value == 40 && aws_autoscaling_group.portal[0].min_size == 2 && aws_autoscaling_group.portal[0].max_size == 3 && output.bootstrap_summary.package_version == "1.0.0" && output.bootstrap_summary.format == "mime_multipart" && output.bootstrap_summary.compressed_bytes < 16384
    error_message = "Versión et: objetivo 40 %, mínimo 2, máximo 3, paquete ET 1.0.0 en MIME bajo 16 KiB."
  }
}
run "blue_green_contingency_new_generation" {
  command = plan
  module { source = "./modules/infrastructure" }
  variables {
    stage         = "portal"
    app_version   = "et"
    release       = { portal_package = "et", replacement = "blue_green", asg_generation = "et" }
    cpu_policy    = { target_percent = 40, detailed_monitoring = true }
    portal_limits = { max_load_seconds = 600, max_cpu_percent = 90, max_workers = 2 }
    authorization = { teacher_reference = "SYNTHETIC-NOT-APPROVED", permissions_verified = true, inventory_verified = true, operator_token_prepared = true }
  }
  assert {
    condition     = aws_autoscaling_group.portal[0].name == "na-u3-c50-a008-aws-asg-et" && length(aws_autoscaling_group.portal[0].instance_refresh) == 0 && aws_autoscaling_group.portal[0].min_elb_capacity == 2 && aws_autoscaling_policy.cpu[0].autoscaling_group_name == "na-u3-c50-a008-aws-asg-et"
    error_message = "Contingencia azul/verde: generación nueva del ASG en el mismo TG, sin refresh, esperando dos destinos sanos."
  }
}
run "et_ceilings_rejected_for_u3_package" {
  command = plan
  module { source = "./modules/infrastructure" }
  variables {
    portal_limits = { max_load_seconds = 600, max_cpu_percent = 90, max_workers = 2 }
  }
  expect_failures = [var.portal_limits]
}
