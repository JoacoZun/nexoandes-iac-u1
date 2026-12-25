# E02 — Configuración prevista y plan previo de ensayos U3

Estado: **PROPUESTA pendiente de autorización docente**. Redactado el 5 de diciembre de 2026.
Ningún valor de este documento se ha observado aún en AWS. Los límites se declaran antes del
ensayo y no se ajustan retrospectivamente.

## 1. Configuración prevista

| Parámetro | Valor propuesto | Justificación |
|---|---|---|
| Región / AZ | us-east-1, dos AZ disponibles (preflight) | Continuidad con U2 |
| Instancia | t3.micro, Ubuntu 24.04 LTS x86_64 (AMI Canonical vía SSM) | 2 vCPU: permite 2 procesos de carga |
| Créditos T3 | Verificar el valor por defecto; si es `standard`, solicitar `unlimited` | En `standard` la CPU puede limitarse a la línea base y anular el ensayo |
| Capacidad mínima / inicial / máxima | **2 / 2 / 3** | 2 conserva el servicio durante la falla; 3 deja margen de crecimiento |
| Reserva transitoria | **2** | Ver §2 |
| Política | Target tracking `ASGAverageCPUUtilization`, objetivo **25 %**, scale-in habilitado | Compatible con el generador CPU (§3) |
| Monitoreo | **Detallado (60 s)** | Con 300 s se requiere publicación por minuto (§3) |
| Warmup de instancia | **300 s** (provisional; medir el bootstrap) | Excluye el bootstrap de la media de la política |
| Gracia de salud | **420 s** desde el lanzamiento (provisional) | El bootstrap debe terminar antes de evaluar la salud ELB |
| Health check TG | `/health`, matcher 200, intervalo 15 s, timeout 5 s, 2/2 | Detección en ≈30–45 s |
| Drenaje | 30 s | Retiro rápido sin cortar respuestas en curso |
| Generador (máximos Portal) | `max_load_seconds` 300, `max_cpu_percent` 70, `max_workers` 2 | Techos del paquete; valores del ensayo en §4 |
| ALB | HTTP 80 solo desde la IP pública del operador (/32) | El token viaja sin TLS: origen restringido |

Atributos administrados:
- **Terraform**: mínimo, máximo, Launch Template, salud, política, alarma y panel.
- **Controlador** (target tracking): `desired_capacity` tras la creación (`ignore_changes` puntual).
- **ASG**: reemplazo por salud ELB.

## 2. Límite de seis EC2 y reserva

- Condición: `EC2 ajenas + máximo ASG + reserva ≤ 6` ⇒ EC2 ajenas + 3 + 2 ≤ 6 ⇒ **como máximo 1 EC2 ajena**.
- Con la política de mantenimiento al 166 %, un reemplazo con capacidad deseada 2 admite floor(2 × 1,66) = 3
  instancias. Con capacidad 3 admite floor(3 × 1,66) = 4. En ambos casos se añade **+1** instancia transitoria.
- La segunda posición cubre la instancia retirada que permanece en `shutting-down`. El Portal la
  sigue contando de forma conservadora mientras la sustituta ya existe.
- Se verifica en el preflight y antes de cada botón (el Portal lo comprueba también). La reserva
  no garantiza el máximo físico.

## 3. Viabilidad del escalamiento

| Paso | Cálculo |
|---|---|
| CPU por proceso | ≈ 70 % de una vCPU (ciclo de 100 ms) |
| Instancia cargada (2 vCPU, 2 procesos) | (70 + 70) / 2 ≈ 70 % + base ≈ 1–2 % ⇒ **≈ 71 %** |
| Instancia sin carga | ≈ 1–2 % |
| Media ASG con 2 instancias | (71 + 2) / 2 ≈ **36,5 %** |
| Objetivo | 25 % ⇒ capacidad calculada ⌈2 × 36,5 / 25⌉ = **3** (= máximo) |
| Con 1 proceso (descartado) | ≈ 36 % en la instancia ⇒ media ≈ 19 % < 25 %: no escala |
| Monitoreo básico (descartado) | Muestras de 5 min; 300 s quedan repartidos en 2 periodos (≈ 18 %): no escala |
| Monitoreo detallado | La alarma TT alta suele exigir 3 de 3 muestras de 60 s; 300 s ≈ 4 min completos ⇒ activación esperada entre t0 + 4 y t0 + 6 min, con la latencia de publicación |
| Reducción | La alarma TT baja suele exigir 15 de 15 muestras ⇒ ≈ 15–20 min después del fin de carga |

Margen y riesgo: 36,5 % frente a 25 % deja 11,5 puntos de margen. Los periodos reales de las
alarmas TT se registran con `describe-alarms` después del despliegue, **antes** del ensayo. Si no
coinciden con lo previsto, se informa al docente antes de pulsar el botón.

## 4. Ensayo de demanda (E05)

Precondiciones (todas registradas por el observador):
- Capacidad 2/2 InService Healthy.
- 2 destinos healthy.
- Media de CPU < 10 %.
- Sin ensayo abierto.
- Más de 300 s desde el último InService.
- Inventario + reserva ≤ 6.
- Al menos **75 min** de sesión restante.

| Tiempo | Acción / expectativa |
|---|---|
| t0 − 10 min | Iniciar `observer.py watch --label demanda-01 --minutes 75`; `snapshot` de la base |
| t0 | Portal → Generar carga: **300 s, 70 %, 2 procesos**. Anotar `trial_id` e instancia receptora |
| t0 + 4–6 min | Alarma TT alta en ALARM; actividad "desired 2 → 3" con causa de alarma |
| t0 + 5 min | Fin de carga (`load_stopped`, `done/<id>.json`) |
| t0 + 6–12 min | Tercera instancia InService y healthy; `/api/check` muestra un tercer `instanceId` |
| t0 + 20–40 min | Alarma TT baja; actividad "desired 3 → 2"; terminación de una instancia |
| Final | 2/2 healthy durante 5 min; cerrar el ensayo con `CIERRE VERIFICADO`; detener el observador |

Aceptación:
1. Actividad de aumento con causa de alarma TT antes de t0 + 12 min.
2. Nueva instancia healthy en el TG y presente en las respuestas `/api/check` (≥ 2 identidades distintas durante la carga y ≥ 3 tras el aumento).
3. Actividad de reducción antes de 45 min tras el fin de carga.
4. `desired` nunca < 2.
5. Inventario ≤ 6.
6. `/api/check` 200 con versión/build esperados durante todo el ensayo; se permiten fallos aislados ≤ 2 % de las muestras.

Detención:
- Inventario cerca de 6.
- Sesión < 30 min.
- Error de coordinación del Portal.
- Una instancia no termina el bootstrap.

Contingencia:
- Si no escala antes de t0 + 12 min, se **conserva el intento**, no se modifica la capacidad, se cierra el ensayo cuando el grupo esté estable y se consulta al docente antes de repetir.

## 5. Ensayo de falla (E06)

Precondiciones:
- Demanda cerrada.
- Base 2/2 healthy.
- La instancia receptora lleva **> 420 s desde InService** (registro de actividad ASG) y > 300 s de warmup.
- Inventario + reserva ≤ 6.
- Al menos **45 min** de sesión.

| Tiempo | Acción / expectativa |
|---|---|
| t0 − 5 min | `observer.py watch --label falla-01 --minutes 40`; `snapshot` |
| t0 | Portal → Iniciar falla: `FALLA i-…` en la instancia confirmada. Anotar `trial_id`, ID y UTC |
| t0 + 0–45 s | `/health` y `/api/check` de esa instancia responden 503 (≈ 50 % de las muestras vía ALB) |
| t0 + ≤ 45 s | TG marca unhealthy (motivo `Target.ResponseCodeMismatch`); el ALB deja de enviarle tráfico |
| t0 + ≤ 3 min | Actividad ASG: instancia marcada Unhealthy y lanzamiento de la sustituta (antes de retirar la otra) |
| t0 + 5–9 min | Sustituta InService y healthy; `/api/check` 200 con nueva identidad |
| t0 + 10–15 min | Tras el warmup, terminación de la instancia afectada; capacidad 2/2 |
| Final | 5 min estables; cerrar el ensayo (`CIERRE VERIFICADO`); detener el observador |

Aceptación:
1. Detección (TG unhealthy) ≤ 2 min.
2. Actividad automática de reemplazo ≤ 5 min.
3. Sustituta healthy ≤ 15 min.
4. Instancia afectada retirada ≤ 20 min.
5. Capacidad final 2/2 healthy.
6. `/api/check` 200, `functional: true`, versión/build esperados desde la nueva identidad.

Degradación tolerada: 503 intermitentes de la instancia afectada hasta que el TG la retire
(≤ 2 min). Fuera de esa ventana, ≤ 2 % de fallos. Toda degradación se conserva.

Contingencia:
- Sin detección en 10 min o sin reemplazo en 20 min, se registra como fallo del mecanismo.
- Solo con autorización docente se ejecuta una intervención manual, que se registra como **contingencia** y no como remediación automática.
- No se borra el marcador de falla.

## 5 bis. Cambios del paquete docente 0.1.2 que afectan a los ensayos

| Cambio 0.1.2 | Efecto en el plan |
|---|---|
| Permisos del venv corregidos (`chgrp`/`chmod g+rX`) | Evita `203/EXEC`; el servicio puede arrancar como `nexoandes` |
| El bootstrap espera `/health` 200 local (30 s) y `systemctl is-active` | Si el Portal no arranca, cloud-init falla: se diagnostica antes de la base |
| Rechazo si miembros del ASG ≠ capacidad deseada; falla exige ≥ 2 miembros | Con 2/2/3 se cumple en la base; no iniciar durante transiciones |
| Carga detecta salida prematura de procesos (`worker_exited_early`) | Se registra como causa de fin, no como fin normal |
| Cierre de falla exige que la instancia afectada ya no figure en el ASG **ni en el Target Group** | Esperar el drenaje (30 s) y la desregistración antes de `CIERRE VERIFICADO` |

Versión efectiva: se comprueba en cada EC2 con `package_version = "0.1.2"` en `/api/check`
(observador) y la versión del Launch Template en el ASG.

## 6. Observación y registro

| Elemento | Valor |
|---|---|
| Observador | `u3/scripts/observer.py` en el equipo del operador (independiente de las EC2) |
| HTTP | `GET /api/check` por el DNS del ALB cada 2 s, timeout 4 s; registra estado, latencia, error, identidad, `functional`, versión y build |
| Proveedor | ASG, Target Health, actividades, alarmas e inventario en 2 regiones (ASG, destinos, actividades y alarmas cada 10 s; inventario cada 60 s); métricas 60 s (ventana 20 min) |
| Ventanas | Previa ≥ 5 min; posterior ≥ 5 min tras la estabilidad |
| Tolerancia de cobertura | Huecos > 10 s se listan; cobertura ≥ 95 % de las muestras esperadas |
| Fuentes del panel | CloudWatch (periodo nativo 60 s); se registra la hora de cada datapoint |
| Correlación | commit → ejecución de GitHub Actions → recursos → `trial_id` → UTC → actividad ASG → resultado |
| Archivos | `u3/local/observations/<label>-<UTC>/` (http, aws, metrics, notes JSONL + summary) |

## 6 bis. Criterios de interpretación (alineados con la clase del docente)

| Pregunta | Cómo se responde | Fuente |
|---|---|---|
| ¿Escalamiento o reemplazo? | La **causa** de la actividad ASG: alarma `TargetTracking-…-AlarmHigh` ⇒ demanda; "instance … was taken out of service in response to an ELB system health check failure" ⇒ reemplazo por salud | `describe-scaling-activities` (campo `Cause`) |
| ¿La política actuó? | Estado de la alarma TT, su periodo y datapoints, y una actividad que cambia la capacidad deseada | `describe-alarms` + actividades |
| ¿El dato está vigente? | Marca temporal de cada datapoint frente al fin de la carga; si la última muestra es anterior, se espera y se vuelve a consultar | `get-metric-data` (Timestamps) |
| ¿Cuál es la capacidad actual? | Consulta fresca de miembros y `LifecycleState`; desired ≠ disponible | `describe-auto-scaling-groups` |
| ¿La sustituta funciona? | `/api/check` 200 con **la identidad de la sustituta**; una respuesta de otra instancia no la acredita | Observador HTTP (`instance_id`) |
| ¿Hay función aunque el recurso esté sano? | `/api/check` y salud del TG por separado | Observador + `describe-target-health` |

Las tres fuentes (CloudWatch, API/CLI y HTTP) se correlacionan por UTC y `trial_id`. El observador
deja además CSV continuos (`watch_portal.csv`, `watch_capacity.csv`) como anexo de trazabilidad.
La ausencia de un aumento inmediato no demuestra un error, y una instancia nueva no demuestra
por sí sola un escalamiento: se concluye solo lo que los registros acreditan.

Fin de sesión de Learner Lab (4 h): al reiniciar el laboratorio no se relanzan recursos sin
consultar antes el inventario. Las instancias pueden seguir existiendo (detenidas) y contar
para el límite de seis.

## 7. Sesión y presupuesto (estimados)

- **Duración**: despliegue y base ≈ 60 min; demanda ≈ 45 min; falla ≈ 30 min; verificación y limpieza ≈ 30 min. Total ≈ 3 h dentro de una sesión de 4 h, con una segunda sesión de contingencia.
- **Costo por sesión, inferior a 1 USD** (estimado, por confirmar con el saldo):
  - 2–3 t3.micro ≈ 0,0104 USD/h c/u;
  - ALB ≈ 0,0225 USD/h + LCU;
  - IPv4 pública ≈ 0,005 USD/h c/u;
  - monitoreo detallado prorrateado.
- **Cierre**: si la sesión termina antes de la limpieza, Learner Lab detiene las EC2 y el ASG podría reemplazarlas. Por eso se planifica la limpieza dentro de la misma sesión.

## 8. Autorizaciones solicitadas

Ver `SOLICITUD_DOCENTE.md`.
