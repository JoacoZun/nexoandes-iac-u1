# Remediación de fallas: salud ELB del ASG. Actualización de versión (Examen Transversal):
# estrategia heredada de U2, Instance Refresh Rolling (min 100 %, máximo por reserva), activada
# solo por var.release.replacement. Contingencia declarada: azul/verde por generación del ASG.
locals {
  # Margen transitorio de mantenimiento/refresh: base 2 y reserva 2 sobre máximo 3 => 166 % (3 EC2 con desired 2).
  max_healthy_percentage = min(200, 100 + floor(100 * var.capacity.replacement_reserve / var.capacity.maximum))
}
resource "aws_launch_template" "portal" {
  name_prefix            = "${local.contract.name}-"
  image_id               = var.deployment.ami_id
  instance_type          = var.deployment.instance_type
  user_data              = module.portal.bootstrap.user_data_base64gzip
  update_default_version = false
  iam_instance_profile { name = var.instance_profile_name }
  monitoring { enabled = var.cpu_policy.detailed_monitoring }
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
    instance_metadata_tags      = "disabled"
  }
  network_interfaces {
    device_index                = 0
    associate_public_ip_address = true
    delete_on_termination       = true
    security_groups             = [aws_security_group.ec2.id]
  }
  block_device_mappings {
    device_name = var.deployment.root_device_name
    ebs {
      encrypted             = true
      delete_on_termination = true
      volume_type           = "gp3"
      volume_size           = var.deployment.root_volume_gib
    }
  }
  dynamic "tag_specifications" {
    for_each = toset(["instance", "volume", "network-interface"])
    content {
      resource_type = tag_specifications.value
      tags          = merge(local.contract.tags, { Name = "${local.contract.name}-portal" })
    }
  }
  tags = local.contract.tags
}

# Sin service_linked_role_arn explícito: ASG usa el rol vinculado por defecto ya
# existente (verificado por preflight) y no requiere iam:PassRole adicional.
resource "aws_autoscaling_group" "portal" {
  count                     = local.enabled ? 1 : 0
  name                      = local.asg_name
  min_size                  = var.capacity.minimum
  desired_capacity          = var.capacity.initial
  max_size                  = var.capacity.maximum
  vpc_zone_identifier       = [for s in aws_subnet.public : s.id]
  target_group_arns         = [aws_lb_target_group.portal.arn]
  health_check_type         = "ELB"
  health_check_grace_period = var.health.grace_seconds
  default_instance_warmup   = var.capacity.warmup_seconds
  min_elb_capacity          = var.capacity.minimum
  wait_for_capacity_timeout = "25m"
  capacity_rebalance        = false
  force_delete              = false
  metrics_granularity       = "1Minute"
  enabled_metrics           = ["GroupMinSize", "GroupMaxSize", "GroupDesiredCapacity", "GroupInServiceInstances", "GroupPendingInstances", "GroupTerminatingInstances", "GroupTotalInstances"]
  launch_template {
    id      = aws_launch_template.portal.id
    version = tostring(aws_launch_template.portal.latest_version)
  }
  instance_maintenance_policy {
    min_healthy_percentage = 100
    max_healthy_percentage = local.max_healthy_percentage
  }
  dynamic "instance_refresh" {
    for_each = var.release.replacement == "instance_refresh" ? [true] : []
    content {
      strategy = "Rolling"
      preferences {
        min_healthy_percentage       = 100
        max_healthy_percentage       = local.max_healthy_percentage
        instance_warmup              = var.capacity.warmup_seconds
        skip_matching                = true
        auto_rollback                = true # Retorno automático a la configuración previa si el refresh falla.
        scale_in_protected_instances = "Wait"
        standby_instances            = "Wait"
      }
    }
  }
  dynamic "tag" {
    for_each = local.contract.tags
    content {
      key                 = tag.key
      value               = tag.value
      propagate_at_launch = true
    }
  }
  lifecycle {
    # Solo desired lo administra la policy tras crear el grupo. Min/max/LT siguen auditables.
    ignore_changes = [desired_capacity]
    # Contingencia azul/verde: una generación nueva crea el grupo nuevo y espera min_elb_capacity
    # destinos sanos antes de retirar el anterior (mismo ALB/TG, endpoint estable).
    create_before_destroy = true
    precondition {
      condition     = var.authorization.operator_token_prepared
      error_message = "Preparar y verificar operator.json privadamente ANTES de crear el ASG. No se gestiona en Terraform."
    }
  }
  depends_on = [aws_route.internet, aws_route_table_association.public, aws_vpc_security_group_egress_rule.bootstrap, aws_lb_listener.http, aws_s3_bucket_public_access_block.coordination, aws_s3_bucket_server_side_encryption_configuration.coordination, aws_s3_bucket_policy.coordination, aws_s3_bucket_ownership_controls.coordination]
}
