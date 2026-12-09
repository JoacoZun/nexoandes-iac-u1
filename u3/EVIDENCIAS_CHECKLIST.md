# Lista de control de evidencias U3 (E01–E08)

Objetivo: que toda evidencia obtenida quede incorporada a la ficha. Lección de U2: hubo
evidencias reales que no llegaron a la versión entregada. Cada ítem indica la fuente, dónde
está guardado y su estado. Se revisa **antes** de generar el PDF final, contra los archivos
exactos que se entregan.

Leyenda: ✅ obtenida y archivada · ⏳ pendiente · ⚠️ obtenida con restricción documentada.

## E01 — Arquitectura y señales (CE1)
- ✅ Diagrama y matriz de señales: `u3/E01_SENALES.md`
- ⏳ Versión final del diagrama con **diseño vs. operativo** e IDs reales de recursos (petición explícita del docente en U2)
- ✅ Discrepancia `/api/check` (README 0.1.1 frente a código) registrada; resuelta por el docente en el paquete 0.1.2
- ✅ Actualización del material docente 0.1.1 → 0.1.2 (8 dic 2026) registrada; versión efectiva en EC2 a comprobar con `package_version` de `/api/check`

## E02 — Plan previo y autorización (CE3, CE5)
- ✅ Plan: `u3/E02_PLAN_ENSAYOS.md` (aceptación, detención, capacidad, recuperación, ventanas)
- ✅ Solicitud enviada al docente: 2026-12-06 18:31 UTC (`SOLICITUD_DOCENTE.md`)
- ⏳ Respuesta del docente (texto y hora) → bitácora y `teacher_reference`
- ⏳ Periodos reales de las alarmas de target tracking (`describe-alarms`) **antes** del ensayo

## E03 — IaC, pipeline y base operativa (CE2)
- ✅ CI U3 en verde: `599abc5` (#1), `fdc2114` (#7) → capturas E03-01, E03-07
- ✅ PR U2 #3 (`a80e7a3`) y PR U3 #4 (`2d91667`, merge `3c8f4af`) → E03-02, E03-03
- ✅ Entorno con revisor obligatorio y sin bypass de administradores → E03-04
- ✅ Run `dependencies` #2 (47696712202): plan 5/0/0, aprobación, apply OK, plan posterior `exit_code 0` → E03-08, E03-09, `u3/local/diagnostics/run2/`
- ⏳ Run `portal`: plan, aprobación, apply, base por API (`baseline.json`), plan posterior
- ⏳ Base independiente: `observer.py snapshot --label base-01` + `/api/check` 200 desde ≥2 identidades
- ⏳ Captura del Portal en el navegador (identidad, versión, build) y del dashboard con datos

## E04 — Panel, métricas y controles (CE2)
- ⏳ Dashboard `na-u3-c50-a008-operations` con datos reales (CPU de grupo, capacidad, salud, solicitudes/5XX)
- ⏳ Contraste del panel con la CLI (`get-metric-data`, con la hora de cada datapoint)
- ⏳ Captura de los 4 controles del Portal (sin token visible)

## E05 — Ensayo de demanda (CE4)
- ⏳ Carpeta del observador `demanda-01-*`: `http.jsonl`, `aws.jsonl`, `metrics.jsonl`, `notes.jsonl`, `watch_portal.csv`, `watch_capacity.csv`, `summary.json`
- ⏳ `trial_id`, instancia receptora, parámetros (300 s, 70 %, 2 procesos), UTC de inicio y fin
- ⏳ Alarma TT alta → actividad "desired 2→3" con su **causa** → nueva instancia healthy → visible en `/api/check`
- ⏳ Fin de carga (`load_stopped`) → alarma TT baja → actividad 3→2 → 2/2 estable
- ⏳ Cierre `CIERRE VERIFICADO` con verificaciones previas

## E06 — Ensayo de falla (CE6)
- ⏳ Carpeta del observador `falla-01-*` (mismos archivos)
- ⏳ ID afectada, `trial_id`, UTC de inyección, 503 de esa identidad
- ⏳ Target unhealthy con motivo (`Target.ResponseCodeMismatch`)
- ⏳ Actividad ASG con causa de salud ELB → sustituta → InService/healthy → `/api/check` 200 **desde la sustituta**
- ⏳ Retiro de la instancia afectada, capacidad 2/2, tiempos reales de detección y recuperación

## E07 — Coherencia final (CE7)
- ✅ Plan posterior `dependencies`: `exit_code 0`
- ⏳ Plan posterior después de los ensayos (run `portal` solo con plan, apply **rechazado** y registrado)
- ⏳ `observer.py snapshot --label final` con versión y función

## E08 — Bitácora, seguridad y cierre (CE8)
- ✅ Bitácora con commits, ejecuciones, UTC e intentos fallidos: `u3/BITACORA.md`
- ⚠️ Intento fallido run #1 por SCP (`GetBucketObjectLockConfiguration`) y adaptación → E08-02, `diagnostics/run1/apply.log`
- ⚠️ `servicequotas:GetServiceQuota` denegado en el preflight (registrado)
- ✅ Preflight inicial: 0 EC2 y 0 ASG en ambas regiones → `u3/local/preflight/20261206T180945Z`
- ⏳ `final_inventory.py --label antes-cleanup` y `--label final`: todas las categorías en ambas regiones, el state final (conteo de recursos) y la evidencia saneada del backend y su bloqueo (petición explícita del docente en U2)
- ⏳ Run `cleanup`: plan -destroy revisado, aprobación, `cleanup-summary.json`
- ⏳ Eventos del Portal descargados antes de la limpieza: `u3/local/evidence/events`

## Saneamiento antes del PDF/ZIP
- Tapar en capturas: ID de cuenta, IP pública del operador, token, rutas con cuenta.
- Conservar: IDs de recursos, commits, run IDs, UTC.
- El ZIP excluye `u3/local/`, `.terraform/`, state, planes binarios, `operator.json` y credenciales.
