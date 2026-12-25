# Lista de control de evidencias U3 (E01–E08)

Objetivo: que toda evidencia obtenida quede incorporada a la ficha. Lección de U2: hubo
evidencias reales que no llegaron a la versión entregada. Cada ítem indica la fuente, dónde
está guardado y su estado. Se revisa **antes** de generar el PDF final, contra los archivos
exactos que se entregan.

Leyenda: ✅ obtenida y archivada · ⏳ pendiente · ⚠️ obtenida con restricción documentada.

## E01 — Arquitectura y señales (CE1)
- ✅ Diagrama y matriz de señales: `u3/E01_SENALES.md`
- ✅ Diagrama final con **diseño vs. operativo** e IDs reales, tabla de correspondencia y vínculo condición–acción con horas y causas de AWS → `u3/E01_SENALES.md`, `u3/evidencias/E01_diagrama.png`
- ✅ Discrepancia `/api/check` (README 0.1.1 frente a código) registrada; resuelta por el docente en el paquete 0.1.2
- ✅ Actualización del material docente 0.1.1 → 0.1.2 (8 dic 2026) registrada; versión efectiva en EC2 a comprobar con `package_version` de `/api/check`

## E02 — Plan previo y autorización (CE3, CE5)
- ✅ Plan: `u3/E02_PLAN_ENSAYOS.md` (aceptación, detención, capacidad, recuperación, ventanas)
- ✅ Solicitud enviada al docente: 2026-12-06 18:31 UTC (`SOLICITUD_DOCENTE.md`)
- ⚠️ Sin respuesta del docente al 2026-12-11. Ensayos ejecutados **por decisión del estudiante** dentro de los techos del paquete 0.1.2; declarado en `teacher_reference` de los runs #5–#7 y en la bitácora (2026-12-09 ~01:35)
- ✅ Alarmas TT reales (texto de AWS): AlarmHigh 3 datapoints de 60 s > 25,0; AlarmLow 15 datapoints de 60 s < 17,5 → `u3/evidencias/03-demanda-01/watch_capacity.csv` (columna `alarms`)

## E03 — IaC, pipeline y base operativa (CE2)
- ✅ CI U3 en verde: `599abc5` (#1), `fdc2114` (#7) → capturas E03-01, E03-07
- ✅ PR U2 #3 (`a80e7a3`) y PR U3 #4 (`2d91667`, merge `3c8f4af`) → E03-02, E03-03
- ✅ Entorno con revisor obligatorio y sin bypass de administradores → E03-04
- ✅ Run `dependencies` #2 (47696712202): plan 5/0/0, aprobación, apply OK, plan posterior `exit_code 0` → E03-08, E03-09, `u3/local/diagnostics/run2/`
- ✅ Run `portal` #5 (48804815619, `3940e96`): plan 3/1/1 revisado, aprobación, apply 2 min 44 s, base por API, plan posterior `exit_code 0` → E03-10, E03-11, `u3/local/diagnostics/run5/`
- ✅ Historial completo del pipeline con los intentos fallidos #1, #3, #4 → E03-12
- ✅ Base independiente 14:57 UTC: 8/8 HTTP 200 desde 2 identidades, `package_version` 0.1.2 → `u3/evidencias/02-base/snapshot.json`
- ✅ Captura del Portal (identidad, versión, build) → E05-00; dashboard con datos → E04-05

## E04 — Panel, métricas y controles (CE2)
- ✅ Dashboard `na-u3-c50-a008-operations` con datos reales (CPU de grupo y objetivo, capacidad, salud de destinos, alarma) → E04-05; vista general de alarmas → E05-01
- ✅ Contraste con la CLI: serie de 1 min de `get-metric-data` → `u3/evidencias/03-demanda-01/cloudwatch_1min.csv`, `04-falla-01/cloudwatch_1min.csv`
- ✅ Controles del Portal (capturas E05-00 y rechazos 409) y uso por `portal_action.py` registrado sin token → `u3/evidencias/portal-actions.jsonl`

## E05 — Ensayo de demanda (CE4)
- ✅ Observador `demanda-01-20261211T150455Z` (CSV saneados en `u3/evidencias/03-demanda-01/`; JSONL completos en `u3/local/`). Intentos abortados conservados
- ✅ `1b670ce5-d4ba-429a-a2d9-7442941c2b22`, `i-0960a80f63951f3ec`, 300 s / 70 % / 2 procesos, 15:21:18–15:26:18 UTC
- ✅ AlarmHigh 15:25:26 → actividad 2→3 (causa: alarma) → `i-0aa2d821cce31db16` healthy → visible en `/api/check` → E04-05, E04-06
- ✅ Fin de carga 15:26:18 → AlarmLow 15:42:33 → actividad 3→2 (causa: alarma) → 2/2 estable desde 15:43:49 → E04-07, E04-08
- ✅ Cierre 15:49:27 tras ≥5 min en 2/2; disponibilidad 1373/1373 HTTP 200 en todo el registro (15:04:55–15:50:39)

## E06 — Ensayo de falla (CE6)
- ✅ Observador `falla-01-20261211T155129Z` + snapshot `base-falla` → `u3/evidencias/04-falla-01/`. Desviación: solo 16 s de registro previo a la inyección
- ✅ `i-0a86782a857b4fce6`, `881f7865-640f-4c4c-b060-5cca5ea45aec`, 15:51:45 UTC; 6×HTTP 503 entre 15:51:49 y 15:52:07
- ✅ `unhealthy (Target.ResponseCodeMismatch)` desde ~15:52:18
- ✅ 15:53:08 lanzamiento de `i-0cb23273d4c18d5e7` (causa: "unhealthy instance needing to be replaced"), healthy 15:54:39, 200 desde la sustituta 15:54:43 → E05-02
- ✅ Terminación 15:58:31 (causa: "ELB system health check failure"); fuera del TG 15:58:57 y del ASG 16:00:28; 2/2. Detección ≈ 33 s, sustituta sana a 2 min 54 s; cierre 16:15:19

## E07 — Coherencia final (CE7)
- ✅ Plan posterior `dependencies`: `exit_code 0`
- ⚠️ Run `portal` #6 (48835021812): plan **"No changes"**; el apply se **aprobó por error** (debía rechazarse): `0 added, 0 changed, 0 destroyed` y plan posterior `exit_code 0` → `u3/evidencias/07-pipeline/run6-plan-posterior/`
- ✅ Snapshot `final` 16:18:46: 2/2, 6/6 HTTP 200, build `3940e96` → `u3/evidencias/05-final/snapshot.json`

## E08 — Bitácora, seguridad y cierre (CE8)
- ✅ Bitácora con commits, ejecuciones, UTC e intentos fallidos: `u3/BITACORA.md`
- ⚠️ Intento fallido run #1 por SCP (`GetBucketObjectLockConfiguration`) y adaptación → E08-02, `diagnostics/run1/apply.log`
- ⚠️ `servicequotas:GetServiceQuota` denegado en el preflight (registrado)
- ✅ Preflight inicial: 0 EC2 y 0 ASG en ambas regiones → `u3/local/preflight/20261206T180945Z`
- ✅ Inventarios `antes-cleanup` (16:19:09) y `final` (17:41:14): 0 en las 29 categorías, state 0/0, backend con PAB, AES256, versionado y sin lock → `u3/evidencias/06-inventario/`
- ✅ Run `cleanup` #7 (48837218354): plan 0/0/27, aprobado, `27 destroyed`, state vacío, coordinación archivada sin token y eliminada → E08-04, `u3/evidencias/07-pipeline/run7-cleanup/`
- ✅ 7 eventos del Portal descargados antes de la limpieza → `u3/local/evidence/events` (no versionados)

## Correspondencia de capturas (nombres de archivo → evidencia)
Las capturas del 2026-12-11 se nombraron durante la sesión; su evidencia efectiva es:
- E04-05 (dashboard), E05-01 (vista de alarmas) → **E04**
- E04-06, E04-07, E04-08 (actividad ASG por alarma, capacidad 2) → **E05**
- E05-02 (actividad ASG por salud ELB) → **E06**
- E03-12 (historial de runs) → **E03/E08**; E08-04 (summary cleanup) → **E08**

## Saneamiento antes del PDF/ZIP
- Tapar en capturas: ID de cuenta, IP pública del operador, token, rutas con cuenta.
- Conservar: IDs de recursos, commits, run IDs, UTC.
- El ZIP excluye `u3/local/`, `.terraform/`, state, planes binarios, `operator.json` y credenciales.
