# E01 — Arquitectura y clasificación de señales U3

Diseño correspondiente al código de `u3/aws` (módulo `infrastructure`). No es inventario cloud:
los IDs reales se registrarán en E03 tras el despliegue por pipeline. Identidad a008, X=8, c50.

## Diagrama de implementación

```mermaid
flowchart LR
  subgraph Operador["Equipo del operador (origen autorizado /32)"]
    OBS["Observador independiente<br/>observer.py: HTTP /api/check 2 s<br/>+ AWS CLI solo lectura 10/60 s"]
    NAV["Navegador: Portal U3<br/>(token de operador en memoria)"]
  end
  subgraph GH["GitHub"]
    CI["u3-ci.yml: fmt, validate, test,<br/>TFLint, actionlint, Checkov, guards"]
    DEP["u3-deploy.yml (manual):<br/>controles → preflight → plan → gate → apply"]
  end
  subgraph AWS["AWS us-east-1 · VPC 10.8.0.0/16"]
    SGA["SG ALB: TCP 80 solo CIDR autorizados"]
    ALB["ALB na-u3-c50-a008-aws-alb<br/>listener HTTP 80"]
    TG["Target Group …-aws-tg<br/>/health, matcher 200, 15 s × 2"]
    subgraph ASG["ASG na-u3-c50-a008-aws-asg · min 2 · inicial 2 · máx 3<br/>health_check_type ELB · mantenimiento 100–166 %"]
      EC2A["EC2 Ubuntu 24.04 · Portal U3 0.1.2<br/>subred 10.8.10.0/24 (AZ a)"]
      EC2B["EC2 Ubuntu 24.04 · Portal U3 0.1.2<br/>subred 10.8.20.0/24 (AZ b)"]
    end
    LT["Launch Template: IMDSv2, EBS cifrado,<br/>monitoreo detallado, user data base64gzip,<br/>LabInstanceProfile"]
    POL["Target tracking<br/>ASGAverageCPUUtilization 25 %"]
    CW["CloudWatch: métricas EC2/ASG/ELB,<br/>alarmas TT (gestionadas por AWS),<br/>alarma informativa UnHealthyHostCount,<br/>dashboard …-operations"]
    S3C["S3 coordinación (privado, AES256, TLS)<br/>na-u3-c50-a008/control/: operator.json,<br/>active.json, stop/, done/, events/"]
    S3S["S3 backend Terraform (separado)<br/>u3/c50/a008/aws/terraform.tfstate + planes"]
    IGW["Internet Gateway<br/>(salida bootstrap 80/443: apt, PyPI, APIs AWS)"]
  end
  NAV -->|HTTP 80| SGA --> ALB --> TG --> EC2A & EC2B
  OBS -->|GET /api/check| ALB
  OBS -.->|Describe*/GetMetricData| CW
  EC2A & EC2B -->|CPUUtilization 60 s| CW
  TG -->|Healthy/UnHealthyHostCount| CW
  CW -->|alarma TT alta/baja| POL -->|ajusta desired| ASG
  TG -->|salud ELB unhealthy| ASG
  ASG -->|lanza/retira con| LT
  EC2A & EC2B -->|perfil LabInstanceProfile:<br/>Get/Put/Delete prefijo, Describe*| S3C
  EC2A & EC2B -->|bootstrap| IGW
  CI --> DEP -->|plan/apply| S3S
  DEP -->|crea/actualiza recursos| AWS
```

Relaciones clave:
- El generador del Portal carga CPU **en una instancia**; no genera solicitudes al ALB.
- El dashboard y el panel del Portal **observan**; solo dos mecanismos **actúan**: la política
  target tracking (capacidad) y la salud ELB del ASG (reemplazo).
- El Portal nunca modifica EC2/ASG/ELB/CloudWatch. La falla la inyecta el operador; la corrección
  la ejecuta el ASG.
- `/api/check` (paquete 0.1.2) es una comprobación funcional local: no consulta S3. `/api/status`
  sí lee la coordinación S3. La discrepancia del README 0.1.1 quedó corregida por el docente en
  el README 0.1.2 ("`/api/check` y `/health` son comprobaciones locales: no consultan S3").

## Matriz de señales

| # | Señal | Clase | Fuente | Recurso / dimensiones | Unidad | Agregación | Periodo | Condición | Criticidad | Impacto | Decisión | Tipo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 | CPUUtilization del grupo | **Demanda** | AWS/EC2 | `AutoScalingGroupName=na-u3-c50-a008-aws-asg` | % | Average entre instancias fuera de warmup | 60 s (monitoreo detallado) | > 25 % en alarma TT alta (verificar periodos reales tras desplegar); < objetivo sostenido en alarma TT baja | Media | Saturación degrada latencia; exceso de capacidad aumenta costo | Target tracking ajusta `desired` entre 2 y 3 | **Acción automática** |
| S2 | CPUUtilization por instancia | Demanda (diagnóstico) | AWS/EC2 | `InstanceId` | % | Average | 60 s | Instancia cargada ≈ 70 % | Baja | Explica la dilución de S1 | Ninguna; interpretación | Observación |
| S3 | Estado de destino | **Salud** | Health check del ALB | TG `…-aws-tg`, `/health`, puerto 80 | healthy / unhealthy | 2 resultados consecutivos | Intervalo 15 s, timeout 5 s | 2 fallos (≈30–45 s) ⇒ unhealthy | **Alta** | Destino sin servir; el ALB retira tráfico | ASG (salud ELB) marca Unhealthy y reemplaza la instancia | **Acción automática** |
| S4 | UnHealthyHostCount | Salud | AWS/ApplicationELB | `LoadBalancer`, `TargetGroup` | Count | Maximum | 60 s | ≥ 1 en 2 de 2 periodos; datos ausentes = `missing` | Alta | Hace visible la detección | Alarma sin acciones | **Alerta informativa** |
| S5 | HealthyHostCount | Salud / disponibilidad | AWS/ApplicationELB | `LoadBalancer`, `TargetGroup` | Count | Maximum | 60 s | < capacidad deseada | Alta | Capacidad útil inferior a la prevista | Panel; criterio de aceptación | Observación |
| S6 | Group Desired / InService / Pending / Terminating | Capacidad | AWS/AutoScaling | `AutoScalingGroupName` | Count | Average | 60 s | Desired ≠ InService por más que bootstrap + warmup | Media | Capacidad transitoria; verifica acción del controlador | Panel; aceptación | Observación |
| S7 | `/api/check` vía ALB | **Función** | Observador externo (HTTP) | Endpoint DNS del ALB | Código HTTP, latencia, `functional`, `identity`, `app_version`, `build` | Muestra individual | Cada 2 s, timeout 4 s | Correcto: 200 + `functional: true` + versión/build esperados. Fallo: ≠200, timeout o `functional: false` | **Crítica** | El usuario no recibe servicio aunque el recurso figure sano | Aceptación de ensayos; contingencia humana si se excede el plan | Observación / aceptación |
| S8 | RequestCount y HTTPCode_Target_5XX_Count | Función agregada | AWS/ApplicationELB | `LoadBalancer`, `TargetGroup` | Count | Sum | 60 s | 5XX > 0 durante la falla | Media | Cuantifica la degradación | Panel | Observación |
| S9 | Actividades ASG y estado de alarmas TT | Eventos del controlador | `describe-scaling-activities`, `describe-alarms` | ASG y alarmas `TargetTracking-…` | Evento con UTC y causa | — | Consulta cada 10 s | Actividad con causa de alarma o de salud | Alta (evidencia) | Prueba quién actuó y cuándo | Evidencia E05/E06 | Observación |

Justificación de la criticidad:
- **Función (S7) es crítica**: es lo que percibe el usuario. Un destino sano no garantiza función.
- **Salud (S3–S5) es alta**: una pérdida de destino reduce la capacidad útil a la mitad.
- **Demanda (S1) es media**: el exceso de CPU degrada gradualmente y tiene margen de capacidad.

Separación entre alerta y acción:
- **Acciones automáticas**: S1 (alarmas TT creadas y gestionadas por AWS → política → ASG) y S3
  (salud ELB → ASG).
- **Alerta informativa**: S4, sin `alarm_actions`; avisa pero no repara.
- **Observaciones**: el resto. Una alarma o el retiro de tráfico no acreditan reparación: se
  exige actividad ASG y nueva identidad (E06).

Vigencia de datos: cada muestra conserva su marca CloudWatch o UTC de consulta. La ausencia de
datos no equivale a cero ni a estado sano. Consultar cada 10 s no genera datapoints nuevos: el
periodo nativo es 60 s.
