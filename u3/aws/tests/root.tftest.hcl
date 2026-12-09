mock_provider "aws" {
  override_during = plan
  mock_resource "aws_lb_target_group" {
    defaults = { arn = "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/synthetic/0000000000000000", arn_suffix = "targetgroup/synthetic/0000000000000000" }
  }
  mock_resource "aws_lb" { defaults = { arn = "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/synthetic/0000000000000000", arn_suffix = "app/synthetic/0000000000000000", dns_name = "synthetic.invalid" } }
  mock_resource "aws_cloudwatch_metric_alarm" { defaults = { arn = "arn:aws:cloudwatch:us-east-1:000000000000:alarm:synthetic" } }
  mock_resource "aws_launch_template" { defaults = { id = "lt-00000000000000000", latest_version = 1 } }
}
variables {
  asg_service_linked_role_arn = "arn:aws:iam::000000000000:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling"
  build_ref                   = "synthetic-offline"
  app_version                 = "v1"
  coordination_bucket         = "synthetic-na-u3-c50-a008-control"
  state_bucket_name           = "synthetic-u3-state"
  instance_profile_name       = "LabInstanceProfile"
  other_ec2_count             = 0
  deployment = {
    account_id = "000000000000", region = "us-east-1", availability_zones = ["us-east-1a", "us-east-1b"], ami_id = "ami-00000000000000000", instance_type = "t3.micro", root_device_name = "/dev/sda1", root_volume_gib = 8, allowed_http_cidrs = ["192.0.2.0/24"]
  }
  capacity      = { minimum = 2, initial = 2, maximum = 3, replacement_reserve = 2, warmup_seconds = 120 }
  health        = { grace_seconds = 300, deregistration_seconds = 30 }
  cpu_policy    = { target_percent = 25, detailed_monitoring = true }
  portal_limits = { max_load_seconds = 60, max_cpu_percent = 30, max_workers = 1 }
  authorization = { teacher_reference = "SYNTHETIC-NOT-APPROVED", permissions_verified = true, inventory_verified = true, operator_token_prepared = false }
}
run "independent_root_dependencies" {
  command = plan
  assert {
    condition     = output.context.state_key == "u3/c50/a008/aws/terraform.tfstate" && output.context.state_bucket != output.coordination.bucket && !output.controller.enabled && output.bootstrap.template_sha256 == "afff06ef9956693922e8b3ea052be8a99bb3b6cdc8dbcde83f90b1259bf4b1e6"
    error_message = "Contexto/state U3 independiente y plantilla intacta."
  }
}
run "invalid_open_http_rejected" {
  command = plan
  variables {
    deployment = {
      account_id = "000000000000", region = "us-east-1", availability_zones = ["us-east-1a", "us-east-1b"], ami_id = "ami-00000000000000000", instance_type = "t3.micro", root_device_name = "/dev/sda1", root_volume_gib = 8, allowed_http_cidrs = ["0.0.0.0/0"]
    }
  }
  expect_failures = [var.deployment]
}
