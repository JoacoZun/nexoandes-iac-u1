variable "x" {
  description = "X=8 ratificado en el proyecto; no autoriza operaciones cloud."
  type        = number
  default     = 8
  nullable    = false
  validation {
    condition     = var.x >= 1 && var.x <= 254 && floor(var.x) == var.x
    error_message = "X debe ser un entero de 1 a 254."
  }
}

variable "course" {
  description = "c50 por sección 50: equivalencia asumida, sin ratificación documental adicional."
  type        = string
  default     = "c50"
  nullable    = false
  validation {
    condition     = can(regex("^c[0-9]{2}$", var.course))
    error_message = "El curso debe tener formato cNN."
  }
}

variable "build_ref" {
  description = "Build del artefacto futuro; sin default real. Las pruebas usan synthetic-offline."
  type        = string
  nullable    = false
  validation {
    condition     = can(regex("^[A-Za-z0-9._-]{4,80}$", var.build_ref))
    error_message = "El build debe ser una referencia no secreta de 4 a 80 caracteres."
  }
}

variable "app_version" {
  description = "Versión funcional explícita; package_version docente 0.1.2 es otro campo."
  type        = string
  nullable    = false
  validation {
    condition     = can(regex("^[A-Za-z0-9._-]{1,40}$", var.app_version))
    error_message = "Versión funcional no vacía, sin espacios ni secretos."
  }
}

variable "portal_settings" {
  description = "Entradas del Portal, sin credenciales ni token. Valores reales pendientes de verificaciones autorizadas."
  type = object({
    account_id          = string
    aws_region          = string
    asg_name            = string
    target_group_arn    = string
    coord_bucket        = string
    coord_prefix        = string
    replacement_reserve = number
    max_load_seconds    = number
    max_cpu_percent     = number
    max_workers         = number
  })
  nullable = false
  validation {
    condition = (
      can(regex("^[0-9]{12}$", var.portal_settings.account_id)) &&
      contains(["us-east-1", "us-west-2"], var.portal_settings.aws_region) &&
      can(regex("^[A-Za-z0-9_-]{1,255}$", var.portal_settings.asg_name)) &&
      can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.portal_settings.coord_bucket)) &&
      can(regex("^[a-z0-9][a-z0-9/_-]{2,100}$", var.portal_settings.coord_prefix)) &&
      startswith(var.portal_settings.target_group_arn, "arn:aws:elasticloadbalancing:${var.portal_settings.aws_region}:${var.portal_settings.account_id}:targetgroup/") &&
      can(regex("^arn:aws:elasticloadbalancing:[a-z0-9-]+:[0-9]{12}:targetgroup/[A-Za-z0-9-]{1,32}/[0-9a-f]{16}$", var.portal_settings.target_group_arn))
    )
    error_message = "Cuenta, región, nombres, prefijo o ARN TG inválidos o incoherentes."
  }
  validation {
    condition = alltrue([
      var.portal_settings.replacement_reserve >= 1 && var.portal_settings.replacement_reserve <= 3 && floor(var.portal_settings.replacement_reserve) == var.portal_settings.replacement_reserve,
      var.portal_settings.max_load_seconds >= 5 && var.portal_settings.max_load_seconds <= 300 && floor(var.portal_settings.max_load_seconds) == var.portal_settings.max_load_seconds,
      var.portal_settings.max_cpu_percent >= 10 && var.portal_settings.max_cpu_percent <= 70 && floor(var.portal_settings.max_cpu_percent) == var.portal_settings.max_cpu_percent,
      var.portal_settings.max_workers >= 1 && var.portal_settings.max_workers <= 2 && floor(var.portal_settings.max_workers) == var.portal_settings.max_workers,
    ])
    error_message = "Reserva 1–3, duración 5–300 s, CPU 10–70 y procesos 1–2; solo enteros. Son techos técnicos, no autorización."
  }
}

variable "portal_package" {
  description = "Paquete docente renderizado: u3 (base 0.1.2) o et (Examen Transversal 1.0.0)."
  type        = string
  default     = "u3"
  nullable    = false
  validation {
    condition     = contains(["u3", "et"], var.portal_package)
    error_message = "Paquete docente desconocido."
  }
}
