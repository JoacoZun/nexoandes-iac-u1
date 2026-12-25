# Examen Transversal — cambio operacional controlado hacia `et`

Identidad: a008 · c50 · X=8 · Joaquín Fernando Zúñiga Castro. Contexto de ejecución: AWS
`us-east-1` (inventario también en `us-west-2`), root `u3/aws`, state
`u3/c50/a008/aws/terraform.tfstate` en S3 con bloqueo nativo. Azure: solo código en `u2/azure`.

Este documento declara **antes de ejecutar** el análisis, la aceptación, la contingencia y el
procedimiento. Los resultados reales se registran en `u3/BITACORA_ET.md` y en
`u3/evidencias-et/`. No se ajustan estos criterios después de observar resultados.

## 1. Requerimiento y base de partida

| Requerimiento del examen | Estado en la base U3 (commit `8fa3413`, integrado en `main` por PR) | Cambio evaluado |
|---|---|---|
| Versión `et` identificable con build trazable | Paquete U3 0.1.2, `app_version` v1, build = commit | Paquete ET 1.0.0, `app_version` **et**, build = commit del pipeline |
| Base 2 sanas, ASG mín 2 / máx 3 | 2/2/3 (heredado) | Sin cambio (se verifica) |
| Target tracking CPU media del grupo 40 % | `ASGAverageCPUUtilization` 25 % | **40 %** |
| Reemplazo con endpoint estable y ≥ 2 destinos sanos | Sin estrategia ejecutada en U3 | **Instance Refresh Rolling** heredado de U2 (mín 100 %, máx 166 %, warmup 300 s, auto-rollback) |
| Versión recuperable | — | LT anterior conservada (versión numérica) + commit base; auto-rollback |
| Azure v1 conservada | `u2/azure`, sin cambios ni despliegue | Sin cambios (verificable con `git diff --stat main..HEAD -- u2/`) |

La infraestructura U3 fue retirada el 2026-12-11 (run #7). Antes del cambio se **restablece la
base** desde `main` (código U3 sin el cambio) con el mismo pipeline, y esa ejecución se registra
por separado del cambio evaluado.

## 2. Impacto por componente y contexto

| Componente | Archivo | Efecto en el plan esperado |
|---|---|---|
| Plantilla/artefacto | `u3/templates/user_data_et.sh.tpl` (docente, byte a byte) + `u3/modules/portal` | Launch Template: nueva versión (user data MIME gzip) — `update` en sitio |
| Parámetros del Portal | `u3/aws/release.json` (versionado, no secreto) | `app_version` et, límites ET 600 s / 90 % / 2 procesos |
| ASG | `compute.tf` | `update`: versión de LT + bloque `instance_refresh` (el provider inicia el refresh) |
| Política | `monitoring.tf` vía `cpu_policy.target_percent` | `update`: objetivo 25 → 40 |
| Panel | `monitoring.tf` | `update`: anotación del objetivo 40 |
| Pipeline | `u3/scripts/deployment.py`, `u3-deploy.yml` | Lee `release.json`; observa el refresh hasta estado terminal; base por API exige la versión de LT aplicada |
| Salidas | `outputs.tf` | `launch_template_version`, paquete y formato del bootstrap |
| Azure | `u2/azure` | **Ninguno**: root, provider, state y workflow distintos; el plan U3 no contiene recursos `azurerm_*` |

Dependencias compartidas protegidas: backend S3 (`nexoandes-tfstate-est8-1793333880`, solo
lectura/escritura de la key U3), bucket de coordinación (creado y retirado por el pipeline),
`LabInstanceProfile` existente (sin IAM nueva), ALB/TG/endpoint (no se reemplazan).

### Restricción detectada antes de ejecutar: permisos del venv en ET 1.0.0

La plantilla ET 1.0.0 crea `/opt/nexoandes/venv` como root con `umask 027` y **omite** la
corrección publicada por el docente en U3 0.1.2 (`chgrp -R nexoandes` y `chmod -R g+rX` sobre
el venv). Reproducción offline (Ubuntu, mismos pasos): `runuser -u nexoandes -- venv/bin/python`
→ `Permission denied`; con las dos líneas de 0.1.2 → ejecuta. En systemd (`User=nexoandes`)
produce `203/EXEC`: `/health` no responde y ninguna instancia `et` quedaría sana.

**Adaptación adoptada (sin modificar la plantilla, hash intacto):** el user data ET se entrega
como MIME multipart de cloud-init. Parte 1 = plantilla oficial renderizada; parte 2 =
`u3/modules/portal/files/et_venv_permissions.sh`, que aplica solo esas dos líneas y reinicia
`nexoandes-et`. Tamaño gzip ≈ 13 KB (< 16 KiB, verificado por precondición). No hubo respuesta
docente; la decisión es del estudiante y se declara como contingencia en la ficha.

> **Corrección tras ejecución (INC-ET-002, 2026-12-25):** en EC2 el MIME multipart no se ejecutó.
> cloud-init 26.2 de la AMI registró `Failed calling handler ShellScriptPartHandler` en ambas
> partes: corrompe el texto no ASCII de partes MIME sin `Content-Transfer-Encoding` (defecto
> corregido aguas arriba en cloud-init #7102, posterior a 26.2). Reproducido offline con el código
> de 26.2 (`UnicodeEncodeError`). Base64 por parte lo evita pero eleva el user data a ≈ 19,7 KB
> (> 16 KiB). Se adopta un **script único** (mismo formato que U3): un envoltorio escribe con
> heredoc entre comillas la plantilla renderizada byte a byte (parte 1) y la corrección (parte 2)
> y las ejecuta en orden. Verificado offline con cloud-init 26.2: script aceptado, partes
> idénticas byte a byte, ≈ 13 KB gzip.

## 3. Alternativas

| Alternativa | Continuidad | Reproducibilidad | Permisos / riesgo | Capacidad temporal | Decisión |
|---|---|---|---|---|---|
| **A. Instance Refresh Rolling (heredada U2)** | 100 % sano mínimo; una sustituta a la vez; mismo ALB/TG | Lo inicia el provider al cambiar el LT; parámetros en código | Requiere `autoscaling:StartInstanceRefresh`; en U2 hubo **403 por SCP** (INC-U2-001) | 3 EC2 (166 % de 2) | **Seleccionada** por ser la estrategia heredada y un único controlador |
| B. Azul/verde por generación del ASG | 2 sanas nuevas antes de retirar las anteriores (`min_elb_capacity`) | Cambio de `asg_generation` en `release.json`; `create_before_destroy` | Solo APIs ya usadas (crear/eliminar ASG) | 4 EC2 (2+2); peor caso 6 | **Contingencia** si A es denegada |
| C. Cambiar LT y terminar instancias a mano | Depende del operador | No reproducible | Dos controladores | 3 | Rechazada |
| D. Recrear todo el entorno | Cambia el endpoint | Reproducible | Interrumpe el servicio | — | Rechazada |

## 4. Inventario, reserva y límite de seis EC2

Se consulta en ambas regiones antes de cada etapa (`preflight_readonly.sh`, preflight del
pipeline y `final_inventory.py`), contando todas las EC2 no terminadas (incluidas detenidas).

| Escenario | EC2 externas (E) | Grupo | Reserva / transitorias | Total | ≤ 6 |
|---|---|---|---|---|---|
| Regla del pipeline y del Portal | E | máx 3 | reserva 2 | E + 5 | exige E ≤ 1 |
| Base | E | 2 | — | E + 2 | sí |
| Refresh (A) | E | 2 | +1 sustituta (166 %) | E + 3 | sí |
| Azul/verde (B) | E | 2 nuevas | 2 anteriores (peor caso 3+3) | E + 4 (E + 6) | sí con E = 0 |
| Demanda | E | 3 | — | E + 3 | sí |
| Falla | E | 2 | +1 sustituta | E + 3 | sí |

Sin margen (E > 1) no se despliega ni se inician controles del Portal.

## 5. Tiempos declarados

- Métrica: `AWS/EC2 CPUUtilization`, dimensión `AutoScalingGroupName`, estadística Average,
  **periodo efectivo 60 s** (monitoreo detallado). Alarmas gestionadas por AWS: alta 3 × 60 s
  > 40; baja 15 × 60 s bajo el umbral que AWS cree (se registra el valor real).
- Calentamiento (warmup) 300 s; gracia de salud 420 s desde InService; health check
  `/health` 15 s × 2; drenaje 30 s.
- Observador independiente desde el origen autorizado: HTTP `/api/check` cada **2 s**, timeout
  **4 s**, sin reintentos ocultos; ASG/TG/actividades/refresh cada **10 s**; inventario cada 60 s.

## 6. Aceptación y contingencia de la actualización

Ventana declarada: desde **5 min antes** del apply hasta **10 min después** del refresh
`Successful`.

Aceptación (todas):
1. `Successful` en `describe-instance-refreshes` del refresh iniciado por el apply.
2. Cada muestra `/api/check` de la ventana: HTTP 200 y `functional: true` (un error de transporte
   o timeout cuenta como fallo). Pueden coexistir `v1`/U3 y `et`/ET durante la transición.
3. En cada consulta de 10 s, ≥ 2 destinos `healthy` en el TG.
4. Al final: todos los destinos sanos son IDs nuevos, en la versión de LT aplicada, y responden
   `phase` ET, `package_version` 1.0.0, `app_version` et y `build` = commit del run.
5. Inventario ≤ 3 EC2 durante el refresh.

Causas de detención y respuesta:
- Refresh `Failed`/`Cancelled` → AWS aplica **auto-rollback**; se verifica `RollbackSuccessful`
  y que los destinos sirvan la versión previa. No se repite a ciegas.
- Refresh exitoso pero aceptación fallida (2–4) → se detiene el avance y se ejecuta el **retorno
  por código**: commit que restaura `release.json` a `{"portal_package": "u3", "app_version": "v1"}`,
  PR, plan revisado y pipeline (otro Instance Refresh hacia la versión recuperable).
- `StartInstanceRefresh` denegado (403) → el apply falla tras actualizar el LT; se registra el
  error y se aplica la **alternativa B** por un commit que fija `replacement: blue_green` y
  `asg_generation: et`, con su propio plan revisado y aprobación.
- Inventario > 6 o salud < 2 por dos consultas seguidas → no se avanza a ensayos.

Aceptación de la alternativa B (si se activa): el nuevo ASG `…-aws-asg-et` registra 2 destinos
sanos en el **mismo** TG antes de que Terraform retire el ASG anterior (`create_before_destroy` +
`min_elb_capacity`); los criterios 2–4 se mantienen; el criterio 5 pasa a **≤ 4 EC2** durante la
transición (2 + 2, dentro del límite de seis). Retorno: nueva generación con `portal_package: u3`.

> **Ejecución real (2026-12-25, INC-ET-001)**: el run #12 confirmó el 403 por SCP en
> `StartInstanceRefresh` tras crear la versión 2 del LT; se aplicó la alternativa B según lo declarado
> (detalle en `BITACORA_ET.md`).

## 7. Ensayos posteriores (separados)

**Demanda.** Base 2/2 sana, sin ensayo abierto. Receptora = backend que responda al control.
Parámetros: **2 procesos × 90 % × 420 s** (techo ET 600 s). Estimación: instancia ≈ 90 %,
media del grupo ≈ 45 % > 40 %. Aceptación: actividad con causa de alarma 2 → 3 (≤ 12 min desde
el inicio), la tercera instancia sana y respondiendo `et`; tras la carga, actividad 3 → 2 por la
alarma baja (≤ 45 min) y 2/2 estable 5 min con `/api/check` 200. Sin carga repetida ni cambio de
capacidad manual.

**Falla.** Tras cerrar la demanda y restablecer 2/2. A = backend que reciba la orden, con más de
420 s desde InService (registro del ASG). Aceptación: A unhealthy en el TG (≤ 2 min), actividad
de reemplazo por salud ELB (≤ 5 min), B con ID nuevo InService/Healthy (≤ 15 min), respuesta
`/api/check` **identificada como B** por el ALB con ET/et/build, A fuera del ASG y del TG (≤ 20
min), 2/2 final. La degradación de la falla no se mezcla con la ventana de la actualización.

## 8. Procedimiento

1. Preflight de solo lectura (Learner Lab activo, credenciales en `~/.aws` y en los 3 secretos).
2. Restablecer base desde `main`: pipeline `dependencies` → cargar `operator.json` privado →
   pipeline `portal`. Observador y snapshot `base-et-0`.
3. PR de `feat/examen-et` → `main` con CI verde; revisión y merge.
4. Observador `actualizacion-et` iniciado ≥ 5 min antes. Pipeline `portal` desde `main`:
   revisar el plan (LT update, ASG update con refresh, política 25 → 40, panel), aprobar.
5. El pipeline espera el refresh hasta estado terminal y verifica la base por API. Se mantienen
   10 min de observación posterior; snapshot `final-actualizacion`.
6. Ensayo de demanda; cierre verificado. Ensayo de falla; cierre verificado.
7. Pipeline `portal` solo plan (plan posterior) e interpretación de diferencias.
8. Eventos del Portal, inventario `antes-cleanup`, pipeline `cleanup`, inventario `final`.

## 9. Resultado de la ejecución (2026-12-25)

- Actualización: tras INC-ET-001 (SCP) e INC-ET-002 (cloud-init 26.2), el run #15 (commit `58cfcab`)
  completó la alternativa B (ASG `…-aws-asg-et2`): 784/784 muestras HTTP 200 hasta la expiración de
  la sesión del Learner Lab (20:15 UTC aprox., restricción del entorno declarada); verificación final
  et-final-02: phase ET, et, 1.0.0, build `58cfcab`, LT v4, 2 destinos sanos.
- Demanda: 2→3 (20:49:01) y 3→2 (21:08:44) por target tracking 40 %; 1 088/1 088 HTTP 200.
- Falla: A `i-068fc1b15226f52b5` → B `i-06e4718d4a844d156`; B respondió ET/et/1.0.0/`58cfcab` por el ALB.
- Plan posterior 0/0/0 (rechazado, run #16); limpieza 0/0/27 (run #17) e inventario final vacío.
- Evidencias: `u3/evidencias-et/` (índice en su README).
