# E01 — Arquitectura y clasificación de señales U3

Identidad a008, X=8, c50. Código: `u3/aws` (módulo `infrastructure`) y paquete docente 0.1.2.
Este documento distingue **diseño** (lo que declara el código) de **operación comprobada**
(recurso real creado por el pipeline el 2026-12-11 con commit `3940e96`, run `portal` #5
48804815619, observado y retirado por el run `cleanup` #7 48837218354). Los IDs reales provienen
del inventario independiente `u3/evidencias/06-inventario/antes-cleanup.json` (16:19:09 UTC) y de
los registros del observador; el inventario `final.json` (17:41:14 UTC) confirma 0 recursos.

Convención del diagrama: **trazo continuo verde** = componente operativo comprobado con su ID real;
**trazo discontinuo gris** = componente de diseño sin ID propio (configuración dentro de otro
recurso) o externo a AWS. Flechas continuas = flujo observado en los ensayos; flechas
discontinuas = consulta de solo lectura del observador.

## Diagrama de implementación (diseño + IDs operativos)

```mermaid
flowchart TB
  classDef op fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#1b1b1b
  classDef dis fill:#f5f5f5,stroke:#757575,stroke-dasharray:5 4,color:#1b1b1b
  subgraph Operador["Equipo del operador (origen autorizado /32)"]
    OBS["Observador independiente observer.py<br/>HTTP /api/check 2 s · AWS CLI solo lectura 10/60 s"]
    PA["portal_action.py / navegador<br/>(token en memoria, nunca registrado)"]
  end
  subgraph GH["GitHub · JoacoZun/nexoandes-iac-u1"]
    CI["u3-ci.yml · U3 offline controls #14 (3940e96)"]
    DEP["u3-deploy.yml · runs #5 portal, #6 plan posterior,<br/>#7 cleanup · entorno nexoandes-u3-approved"]
  end
  subgraph AWS["AWS us-east-1 · vpc-057751fa973aadd14 (10.8.0.0/16)"]
    IGW["igw-0a79b587c1a34bc75<br/>salida bootstrap 80/443"]
    SGA["SG …-aws-alb-20261206192552692800000003<br/>TCP 80 solo /32 del operador"]
    ALB["ALB na-u3-c50-a008-aws-alb<br/>2 ENI con IP pública administrada por AWS"]
    TG["TG na-u3-c50-a008-aws-tg<br/>/health · 200 · 15 s × 2"]
    subgraph ASG["ASG na-u3-c50-a008-aws-asg · min 2 · desired 2 · max 3 · ELB · 100–166 %"]
      EC2A["us-east-1a · 10.8.10.0/24<br/>i-0a86782a857b4fce6 (afectada por la falla)<br/>→ i-0cb23273d4c18d5e7 (sustituta)"]
      EC2B["us-east-1b · 10.8.20.0/24<br/>i-0960a80f63951f3ec (recibió la carga)"]
      EC2C["3.ª instancia por demanda<br/>i-0aa2d821cce31db16 (15:25:34–15:43:49)"]
    end
    SGE["SG …-aws-ec2-20261206192552689400000002<br/>80 solo desde SG del ALB"]
    LT["Launch Template na-u3-c50-a008-aws-20261206202845857500000001<br/>versión 2: paquete 0.1.2, IMDSv2, EBS cifrado,<br/>monitoreo detallado, LabInstanceProfile"]
    POL["Política na-u3-c50-a008-cpu-target<br/>ASGAverageCPUUtilization 25 %"]
    ALH["TargetTracking-…-AlarmHigh-a7d4f80e…<br/>3 × 60 s &gt; 25"]
    ALL["TargetTracking-…-AlarmLow-9381ae56…<br/>15 × 60 s &lt; 17,5"]
    ALU["na-u3-c50-a008-unhealthy-target<br/>informativa, sin acciones"]
    DASH["Dashboard na-u3-c50-a008-operations (global)"]
    S3C["S3 coordinación na-u3-c50-a008-control-ff18f2<br/>prefijo na-u3-c50-a008/control/ · AES256 · PAB"]
    S3S["S3 backend nexoandes-tfstate-est8-1793333880<br/>u3/c50/a008/aws/terraform.tfstate · lockfile S3"]
  end
  PA -->|POST /api/load · /api/fault · /api/close| SGA
  OBS -->|GET /api/check cada 2 s| SGA
  SGA --> ALB --> TG --> ASG
  SGE -.- ASG
  OBS -.->|Describe* · GetMetricData| DASH
  ASG -->|CPUUtilization 60 s| ALH & ALL
  ALH -->|15:25:26 desired 2→3| POL
  ALL -->|15:42:33 desired 3→2| POL
  POL -->|ajusta desired| ASG
  TG -->|15:52:18 unhealthy → reemplazo 15:53:08| ASG
  TG -->|UnHealthyHostCount| ALU
  LT -->|plantilla de lanzamiento| ASG
  ASG -->|perfil de instancia: Get/Put prefijo| S3C
  ASG -->|bootstrap apt/PyPI| IGW
  CI --> DEP
  DEP -->|state| S3S
  DEP -->|crea, verifica y retira| ALB
  class IGW,SGA,ALB,TG,EC2A,EC2B,EC2C,SGE,LT,POL,ALH,ALL,ALU,DASH,S3C,S3S,CI,DEP op
  class OBS,PA dis
```

## Diseño frente a operación comprobada

| Componente | Diseño (código) | Operación comprobada | Evidencia |
|---|---|---|---|
| Red | VPC 10.8.0.0/16, 2 subredes públicas en 2 AZ, IGW | `vpc-057751fa973aadd14`; subredes `subnet-05f0f3f14a0d32df0`, `subnet-0c9d4c56c05319231`; tablas `rtb-00ce4309d9f8732b0`, `rtb-0c14ddaf66c632fc9`; `igw-0a79b587c1a34bc75`; IP privadas 10.8.10.180 y 10.8.20.221 | `06-inventario/antes-cleanup.json`, `05-final/snapshot.json` |
| Entrada | ALB HTTP 80 solo desde CIDR autorizados | `na-u3-c50-a008-aws-alb`; regla del /32 rotada en el run #5 (cambio de IP del operador) | Run #5, bitácora 14:12 |
| Destinos | TG `/health`, 15 s × 2 | `na-u3-c50-a008-aws-tg`; `unhealthy (Target.ResponseCodeMismatch)` visto en la consulta de 15:52:18, ≤ 33 s después de la inyección (consultas cada 10 s) | `04-falla-01/watch_capacity.csv` |
| Cómputo | ASG 2/2/3, salud ELB, gracia 420 s, mantenimiento 100–166 % | 2 instancias base; 3.ª por demanda; sustituta lanzada **antes** de retirar la afectada (100–166 % ejercitado) | E05, E06 |
| Plantilla | LT con user data 0.1.2 base64gzip | Versión 2; `package_version` 0.1.2, build `3940e96` en todas las respuestas | `02-base`, `05-final` |
| Control de capacidad | Target tracking CPU 25 % | `na-u3-c50-a008-cpu-target`; alarmas creadas por AWS con umbrales 25 y 17,5 | `03-demanda-01/watch_capacity.csv` |
| Alerta | UnHealthyHostCount ≥ 1 en 2 de 2, sin acciones | Observada en ALARM entre las consultas de 15:56:08 y 16:01:11, después de que el ASG ya había lanzado la sustituta (15:53:08) | `04-falla-01/watch_capacity.csv` |
| Coordinación | S3 privado con prefijo exclusivo | `na-u3-c50-a008-control-ff18f2`: 7 eventos de los 2 ensayos; archivado sin token y eliminado | Run #7 `cleanup-summary.json` |
| Estado | Backend S3 con lockfile | 27 instancias de recurso antes de la limpieza; 0 después; sin lock pendiente | `06-inventario/*.json` |
| Fuera del alcance comprobado | Región us-west-2 | Sin recursos U3 en ningún momento | inventarios |

Relaciones clave:
- El generador del Portal carga CPU **en una instancia** (`i-0960a80f63951f3ec`, ≈ 70 %); no genera
  solicitudes al ALB. La media del grupo (≈ 35 %) es la que evalúa target tracking.
- El dashboard y el panel del Portal **observan**; solo dos mecanismos **actúan**: la política
  target tracking (capacidad) y la salud ELB del ASG (reemplazo). Ninguna acción fue manual.
- El Portal nunca modifica EC2/ASG/ELB/CloudWatch. La falla la inyecta el operador; la corrección
  la ejecuta el ASG.
- `/api/check` (paquete 0.1.2) es una comprobación funcional local: no consulta S3. `/api/status`
  sí lee la coordinación S3.

## Vínculo condición–acción comprobado

| Condición (señal) | Controlador | Acción esperada | Resultado real (UTC, causa textual de AWS) |
|---|---|---|---|
| S1 > 25 % en 3 periodos de 60 s | AlarmHigh → `na-u3-c50-a008-cpu-target` | desired 2→3 | 15:25:26 "a monitor alarm …AlarmHigh… triggered policy … changing the desired capacity from 2 to 3"; 4 min 8 s después del inicio de la carga |
| S1 < 17,5 % en 15 periodos de 60 s | AlarmLow → misma política | desired 3→2 | 15:42:33 "…AlarmLow… triggered policy … from 3 to 2"; 16 min 15 s después del fin de la carga |
| S3: 2 chequeos fallidos de `/health` | ASG con `health_check_type = ELB` | reemplazo de la instancia | 15:53:08 "an instance was launched in response to an unhealthy instance needing to be replaced"; 15:58:31 "taken out of service in response to an ELB system health check failure" |
| S4 ≥ 1 en 2 de 2 periodos | Ninguno (informativa) | solo aviso | Observada en ALARM de 15:56:08 a 16:01:11 (consultas cada 10 s); no produjo ninguna actividad |
| S7 ≠ 200 | Ninguno (aceptación) | registrar degradación | 6 × 503 entre 15:51:49 y 15:52:07; 1373/1373 × 200 en todo el registro de demanda |

## Matriz de señales

| # | Señal | Clase | Fuente | Recurso / dimensiones | Unidad | Agregación | Periodo | Condición | Criticidad | Impacto | Decisión | Tipo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 | CPUUtilization del grupo | **Demanda** | AWS/EC2 | `AutoScalingGroupName=na-u3-c50-a008-aws-asg` | % | Average entre instancias fuera de warmup | 60 s (monitoreo detallado) | > 25 % en 3 × 60 s (AlarmHigh); < 17,5 % en 15 × 60 s (AlarmLow), según el texto de las alarmas creadas por AWS | Media | Saturación degrada latencia; exceso de capacidad aumenta costo | Target tracking ajusta `desired` entre 2 y 3 | **Acción automática** |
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
