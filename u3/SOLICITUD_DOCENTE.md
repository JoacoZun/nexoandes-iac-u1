# Solicitud de autorización docente — Ensayos U3

Texto para enviar por EVA o correo. Registrar la respuesta (fecha, hora y contenido) en
`BITACORA.md` y usar su referencia como `teacher_reference` en el pipeline.

---

**Asunto:** EV U3 — Solicitud de autorización del plan de ensayos (a008, X=8, c50)

Estimado profesor:

Junto con saludar, solicito la autorización del plan de ensayos de la Evaluación Sumativa U3
antes de ejecutarlos en AWS Academy Learner Lab. El detalle está en `u3/E02_PLAN_ENSAYOS.md`
del repositorio https://github.com/JoacoZun/nexoandes-iac-u1 (rama `feat/nexoandes-u3`).

**1. Identificación.** Joaquín Zúñiga Castro, a008, X=8. Curso registrado como c50; le pido
confirmar que corresponde a mi sección 50.

**2. Configuración.** us-east-1. ASG de t3.micro (Ubuntu 24.04): mínimo 2, inicial 2, máximo 3,
reserva transitoria 2. Con ello, EC2 ajenas + 3 + 2 ≤ 6, es decir, como máximo una EC2 ajena.
Salud ELB con `/health` (15 s × 2), gracia 420 s y warmup 300 s (valores provisionales que
mediré en el despliegue). Reemplazo con la política de mantenimiento al 100–166 %. Sin Instance
Refresh.

**3. Ensayo de demanda.** Generador del Portal en una instancia: **300 s, 70 % por proceso,
2 procesos**. Política target tracking `ASGAverageCPUUtilization` con objetivo **25 %** y
**monitoreo detallado (60 s)**.
- Cálculo: instancia ≈ 71 %, media del grupo ≈ 36,5 %, capacidad calculada 3.
- Con monitoreo básico o con un solo proceso no se alcanzaría el objetivo dentro de 300 s.
- Solicito autorizar el monitoreo detallado y su costo menor.
- Aceptación: aumento antes de 12 min, nueva instancia sirviendo el Portal, reducción antes de
  45 min tras la carga, sin bajar del mínimo.

**4. Ensayo de falla.** Separado, tras restablecer la base. Falla controlada del Portal
(HTTP 503) en una instancia que ya superó la gracia desde InService.
- Detección por el Target Group y reemplazo automático por el ASG con salud ELB.
- Aceptación: detección ≤ 2 min, reemplazo iniciado ≤ 5 min, sustituta healthy ≤ 15 min y
  `/api/check` 200 con la nueva identidad.
- Se toleran 503 intermitentes ≤ 2 min.
- Cualquier intervención manual se registrará como contingencia, no como remediación.

**5. Observación.** Observador independiente desde mi equipo: `/api/check` cada 5 s (timeout
4 s); ASG, salud y actividades cada 20 s; métricas de 60 s. Ventanas previa y posterior ≥ 5 min.

**6. Consultas puntuales:**
- a) Si los créditos T3 de la cuenta resultan en modo `standard`, ¿autoriza configurar
  `unlimited` en el Launch Template para que la CPU no quede limitada a la línea base?
- b) Mi repositorio es individual: el entorno de aprobación de GitHub tendrá como revisor
  requerido a mí mismo (sin bloqueo de auto-revisión). ¿Lo acepta como gate de aprobación?
- c) Para la limpieza final, ¿acepta `terraform destroy` con el mismo backend (registrado),
  además de vaciar el bucket de coordinación tras conservar los registros?

Quedo atento a su autorización o a las adaptaciones que estime necesarias antes de ejecutar.

Saludos cordiales,
Joaquín Zúñiga Castro (a008)
