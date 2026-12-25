variable "x" {
  type    = number
  default = 8
  validation {
    condition     = var.x == 8
    error_message = "Este root está autorizado solo para X=8/a008 del proyecto actual."
  }
}
variable "course" {
  type    = string
  default = "c50"
  validation {
    condition     = var.course == "c50"
    error_message = "cNN; c50 sigue siendo equivalencia asumida con sección 50."
  }
}
variable "build_ref" {
  type = string
  validation {
    condition     = can(regex("^[A-Za-z0-9._-]{4,80}$", var.build_ref))
    error_message = "Referencia no secreta del build requerida."
  }
}
variable "app_version" {
  type = string
  validation {
    condition     = can(regex("^[A-Za-z0-9._-]{1,40}$", var.app_version))
    error_message = "Versión funcional explícita requerida."
  }
}
variable "stage" {
  type    = string
  default = "dependencies"
  validation {
    condition     = contains(["dependencies", "portal"], var.stage)
    error_message = "Solo dependencies o portal. No existe operación destroy en el workflow."
  }
}
variable "deployment" {
  type = object({
    account_id         = string
    region             = string
    availability_zones = list(string)
    ami_id             = string
    instance_type      = string
    root_device_name   = string
    root_volume_gib    = number
    allowed_http_cidrs = list(string)
  })
  validation {
    condition = (
      can(regex("^[0-9]{12}$", var.deployment.account_id)) &&
      contains(["us-east-1", "us-west-2"], var.deployment.region) &&
      length(var.deployment.availability_zones) == 2 && length(toset(var.deployment.availability_zones)) == 2 &&
      alltrue([for az in var.deployment.availability_zones : startswith(az, var.deployment.region)]) &&
      can(regex("^ami-[0-9a-f]{8,17}$", var.deployment.ami_id)) &&
      can(regex("^[a-z0-9]+[.][a-z0-9]+$", var.deployment.instance_type)) &&
      can(regex("^/dev/[a-z0-9]+$", var.deployment.root_device_name)) &&
      var.deployment.root_volume_gib >= 8 && var.deployment.root_volume_gib <= 30 && floor(var.deployment.root_volume_gib) == var.deployment.root_volume_gib &&
      length(var.deployment.allowed_http_cidrs) > 0 &&
      alltrue([for cidr in var.deployment.allowed_http_cidrs : can(cidrnetmask(cidr)) && try(tonumber(split("/", cidr)[1]) >= 24, false)])
    )
    error_message = "Cuenta/región/AMI/AZ/volumen y CIDR HTTP IPv4 /24 o más restrictivos requeridos; no 0.0.0.0/0. Verificar Ubuntu 24.04 x86_64 por preflight real."
  }
}
variable "capacity" {
  type = object({ minimum = number, initial = number, maximum = number, replacement_reserve = number, warmup_seconds = number })
  validation {
    condition = (
      alltrue([for n in [var.capacity.minimum, var.capacity.initial, var.capacity.maximum, var.capacity.replacement_reserve, var.capacity.warmup_seconds] : floor(n) == n]) &&
      var.capacity.minimum >= 1 && var.capacity.initial >= var.capacity.minimum && var.capacity.maximum > var.capacity.initial &&
      var.capacity.replacement_reserve >= 1 && var.capacity.replacement_reserve <= 3 &&
      var.capacity.maximum + var.capacity.replacement_reserve <= 6 && var.capacity.warmup_seconds >= 60 && var.capacity.warmup_seconds <= 900
    )
    error_message = "Capacidad entera, 1<=mínimo<=inicial<máximo; máximo+reserva<=6, reserva 1–3 y warmup 60–900 s. Requiere aprobación."
  }
}
variable "health" {
  type = object({ grace_seconds = number, deregistration_seconds = number })
  validation {
    condition     = var.health.grace_seconds >= 60 && var.health.grace_seconds <= 900 && floor(var.health.grace_seconds) == var.health.grace_seconds && var.health.deregistration_seconds >= 0 && var.health.deregistration_seconds <= 300 && floor(var.health.deregistration_seconds) == var.health.deregistration_seconds
    error_message = "Gracia 60–900 y drenaje 0–300 segundos enteros; tiempos deben aprobarse y medirse desde InService."
  }
}
variable "cpu_policy" {
  type = object({ target_percent = number, detailed_monitoring = bool })
  validation {
    condition     = var.cpu_policy.target_percent > 0 && var.cpu_policy.target_percent < 100
    error_message = "Target CPU entre 0 y 100 exclusivo; justificar dilución del generador, periodo, costo y duración."
  }
}
variable "portal_limits" {
  type = object({ max_load_seconds = number, max_cpu_percent = number, max_workers = number })
  validation {
    condition = (
      var.portal_limits.max_load_seconds >= 5 && var.portal_limits.max_load_seconds <= (var.release.portal_package == "et" ? 600 : 300) && floor(var.portal_limits.max_load_seconds) == var.portal_limits.max_load_seconds &&
      var.portal_limits.max_cpu_percent >= 10 && var.portal_limits.max_cpu_percent <= (var.release.portal_package == "et" ? 90 : 70) && floor(var.portal_limits.max_cpu_percent) == var.portal_limits.max_cpu_percent &&
      var.portal_limits.max_workers >= 1 && var.portal_limits.max_workers <= 2 && floor(var.portal_limits.max_workers) == var.portal_limits.max_workers
    )
    error_message = "Techos docentes enteros: U3 carga 5–300 s y CPU 10–70; ET carga 5–600 s y CPU 10–90; procesos 1–2. No equivalen a autorización."
  }
}
variable "coordination_bucket" {
  type = string
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.coordination_bucket))
    error_message = "Nombre S3 propio único, minúsculas/dígitos/guiones, sin puntos."
  }
}
variable "state_bucket_name" {
  type = string
  validation {
    condition     = length(var.state_bucket_name) >= 3 && var.state_bucket_name != var.coordination_bucket
    error_message = "S3 de coordinación debe ser un bucket distinto del backend."
  }
}
variable "instance_profile_name" {
  description = "Instance profile autorizado existente, normalmente LabInstanceProfile; no crea IAM."
  type        = string
  validation {
    condition     = can(regex("^[A-Za-z0-9+=,.@_-]{1,128}$", var.instance_profile_name))
    error_message = "Nombre de perfil existente requerido; no ARN ni credenciales."
  }
}
variable "other_ec2_count" {
  description = "Inventario independiente fresco de EC2 no terminadas fuera de este ASG, ambas regiones. No garantiza exclusión de lanzamientos ajenos."
  type        = number
  validation {
    condition     = var.other_ec2_count >= 0 && floor(var.other_ec2_count) == var.other_ec2_count && var.other_ec2_count + var.capacity.maximum + var.capacity.replacement_reserve <= 6
    error_message = "EC2 ajenas + máximo ASG + reserva debe ser <=6."
  }
}
variable "asg_service_linked_role_arn" {
  description = "ARN del service-linked role ASG YA existente y autorizado; no se permite creación IAM implícita."
  type        = string
  validation {
    condition     = startswith(var.asg_service_linked_role_arn, "arn:aws:iam::${var.deployment.account_id}:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling") && can(regex("^arn:aws:iam::[0-9]{12}:role/aws-service-role/autoscaling[.]amazonaws[.]com/AWSServiceRoleForAutoScaling(_[A-Za-z0-9+=,.@_-]+)?$", var.asg_service_linked_role_arn))
    error_message = "Debe indicarse el service-linked role ASG existente de la misma cuenta, no un rol nuevo o LabInstanceProfile."
  }
}
variable "authorization" {
  type    = object({ teacher_reference = string, permissions_verified = bool, inventory_verified = bool, operator_token_prepared = bool })
  default = { teacher_reference = "", permissions_verified = false, inventory_verified = false, operator_token_prepared = false }
}

variable "x_ratified" { type = bool }

variable "release" {
  description = "Cambio evaluado: paquete docente, mecanismo de reemplazo y generación del ASG. Default = base U3 restaurada."
  type        = object({ portal_package = string, replacement = string, asg_generation = string })
  default     = { portal_package = "u3", replacement = "none", asg_generation = "" }
  nullable    = false
  validation {
    condition = (
      contains(["u3", "et"], var.release.portal_package) &&
      contains(["none", "instance_refresh", "blue_green"], var.release.replacement) &&
      can(regex("^[a-z0-9]{0,8}$", var.release.asg_generation)) &&
      (var.release.replacement != "blue_green" || var.release.asg_generation != "")
    )
    error_message = "Paquete u3|et, reemplazo none|instance_refresh|blue_green; azul/verde exige una generación nueva del ASG."
  }
}
