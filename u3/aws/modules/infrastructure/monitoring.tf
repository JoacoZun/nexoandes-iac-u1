resource "aws_autoscaling_policy" "cpu" {
  count                     = local.enabled ? 1 : 0
  name                      = "${local.name}-cpu-target"
  autoscaling_group_name    = aws_autoscaling_group.portal[0].name
  policy_type               = "TargetTrackingScaling"
  estimated_instance_warmup = var.capacity.warmup_seconds
  target_tracking_configuration {
    target_value     = var.cpu_policy.target_percent
    disable_scale_in = false
    predefined_metric_specification { predefined_metric_type = "ASGAverageCPUUtilization" }
  }
}

# Informativa: la remediación la controla salud ELB en ASG, no esta alarma sin acción.
resource "aws_cloudwatch_metric_alarm" "unhealthy" {
  alarm_name          = "${local.name}-unhealthy-target"
  alarm_description   = "Informativa: salud ELB/ASG controla reemplazo. Sin datos no implica salud."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "UnHealthyHostCount"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 2
  datapoints_to_alarm = 2
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "missing"
  dimensions          = { LoadBalancer = aws_lb.portal.arn_suffix, TargetGroup = aws_lb_target_group.portal.arn_suffix }
  tags                = local.contract.tags
}

resource "aws_cloudwatch_dashboard" "portal" {
  dashboard_name = "${local.name}-operations"
  dashboard_body = jsonencode({ widgets = [
    { type = "text", x = 0, y = 0, width = 24, height = 3, properties = {
      markdown = "# ${local.name}\nCPU grupo (no CPU individual del botón), capacidad y salud. Sin datos no es cero. Grupos/policy solo existen en etapa portal. Target tracking crea alarmas gestionadas por AWS; consultar actividades ASG en el enlace inferior. HTTP funcional debe observarse externamente."
    } },
    { type = "metric", x = 0, y = 3, width = 12, height = 6, properties = {
      title       = "Demanda CPU grupo y objetivo", region = var.deployment.region, period = var.cpu_policy.detailed_monitoring ? 60 : 300, stat = "Average",
      metrics     = [["AWS/EC2", "CPUUtilization", "AutoScalingGroupName", local.asg_name]],
      annotations = { horizontal = [{ label = "Target tracking CPU", value = var.cpu_policy.target_percent }] }
    } },
    { type = "metric", x = 12, y = 3, width = 12, height = 6, properties = {
      title   = "Capacidad deseada disponible y transitoria", region = var.deployment.region, period = 60, stat = "Average",
      metrics = [for metric in ["GroupDesiredCapacity", "GroupInServiceInstances", "GroupPendingInstances", "GroupTerminatingInstances"] : ["AWS/AutoScaling", metric, "AutoScalingGroupName", local.asg_name]]
    } },
    { type = "metric", x = 0, y = 9, width = 12, height = 6, properties = {
      title   = "Salud de destinos", region = var.deployment.region, period = 60, stat = "Maximum",
      metrics = [for metric in ["HealthyHostCount", "UnHealthyHostCount"] : ["AWS/ApplicationELB", metric, "LoadBalancer", aws_lb.portal.arn_suffix, "TargetGroup", aws_lb_target_group.portal.arn_suffix]]
    } },
    { type = "metric", x = 0, y = 15, width = 24, height = 6, properties = {
      title = "Solicitudes y errores 5XX (suma por minuto; sin datos no es cero)", region = var.deployment.region, period = 60, stat = "Sum",
      metrics = [
        ["AWS/ApplicationELB", "RequestCount", "LoadBalancer", aws_lb.portal.arn_suffix, "TargetGroup", aws_lb_target_group.portal.arn_suffix],
        ["AWS/ApplicationELB", "HTTPCode_Target_5XX_Count", "LoadBalancer", aws_lb.portal.arn_suffix, "TargetGroup", aws_lb_target_group.portal.arn_suffix],
        ["AWS/ApplicationELB", "HTTPCode_ELB_5XX_Count", "LoadBalancer", aws_lb.portal.arn_suffix]
      ]
    } },
    { type = "alarm", x = 12, y = 9, width = 12, height = 3, properties = { title = "Detección informativa de destinos", alarms = [aws_cloudwatch_metric_alarm.unhealthy.arn] } },
    { type = "text", x = 12, y = 12, width = 12, height = 3, properties = {
      markdown = "[Actividades ASG y acciones reales](https://${var.deployment.region}.console.aws.amazon.com/ec2/autoscaling/home?region=${var.deployment.region}#AutoScalingGroups:id=${local.asg_name};view=activity)\nLas alarmas de target tracking se administran por el servicio. Conservar además DescribeScalingActivities, policy/alarms y HTTP con UTC/trial_id fuera de la instancia afectada."
    } }
  ] })
}
