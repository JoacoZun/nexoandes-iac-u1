variable "config" {
  description = "Contrato docente completo y no secreto. El esquema JSON externo rechaza propiedades desconocidas."
  type = object({
    student             = string
    course              = string
    x                   = number
    build               = string
    app_version         = string
    account_id          = string
    aws_region          = string
    asg_name            = string
    target_group_arn    = string
    coord_bucket        = string
    coord_prefix        = string
    instance_limit      = number
    replacement_reserve = number
    max_load_seconds    = number
    max_cpu_percent     = number
    max_workers         = number
  })
  nullable = false
  validation {
    condition = (
      var.config.student == format("a%03d", var.config.x) &&
      var.config.x >= 1 && var.config.x <= 254 && floor(var.config.x) == var.config.x &&
      can(regex("^c[0-9]{2}$", var.config.course)) &&
      startswith(var.config.coord_prefix, "na-u3-${var.config.course}-${var.config.student}/") &&
      var.config.instance_limit == 6 &&
      can(regex("^[A-Za-z0-9._-]{4,80}$", var.config.build)) &&
      can(regex("^[A-Za-z0-9._-]{1,40}$", var.config.app_version))
    )
    error_message = "Identidad, build, versión, límite o prefijo exclusivo incoherentes."
  }
}

variable "package" {
  description = "Paquete docente: u3 (base recuperable 0.1.2) o et (Examen Transversal 1.0.0)."
  type        = string
  default     = "u3"
  nullable    = false
  validation {
    condition     = contains(["u3", "et"], var.package)
    error_message = "Paquete docente desconocido."
  }
}
