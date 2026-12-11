# Evidencias saneadas U3 — sesión 2026-12-11 (UTC)

Extraídas de `u3/local/` (no versionado) para que la evidencia real quede en el repositorio.
Commit desplegado: `3940e960d461c7e7e1c2bc9b0e1bf27cc92687ce`. Detalle cronológico: `u3/BITACORA.md`.

**Saneamiento aplicado**: el ID de la cuenta AWS se reemplaza por `<ACCOUNT_ID>` y la IP pública
del operador por `<OPERATOR_IP>`. No contienen el token del Portal (`operator.json` nunca se registra).
Los registros `.log` del pipeline se guardan como `.txt` (el repositorio ignora `*.log`).
Se conservan IDs de recursos, `trial_id`, run IDs y horas UTC.

| Carpeta | Contenido | Evidencia |
|---|---|---|
| `01-despliegue-portal/` | Observador durante el run `portal` #5 (incluye 503/502 del arranque y errores de transporte de la regla de IP anterior) | E03 |
| `02-base/` | Snapshot `base-01` 14:57: 8/8 HTTP 200, paquete 0.1.2 | E03 |
| `03-demanda-01/` | HTTP cada 2 s, capacidad/alarmas/actividades cada 10 s, CloudWatch 1 min; ensayo `1b670ce5…` | E04, E05 |
| `03-demanda-01/intentos-abortados/` | Arranque del observador cortado por Ctrl+C (conservado) | E08 |
| `04-falla-01/` | Snapshot `base-falla`, observador del ensayo `881f7865…` | E06 |
| `05-final/` | Snapshot `final` 16:18:46 | E07 |
| `06-inventario/` | Inventario independiente antes y después de la limpieza (ambas regiones y global; backend y lock) | E08 |
| `07-pipeline/run6-plan-posterior/` | Plan "No changes", apply 0/0/0, plan posterior `exit_code 0` | E07 |
| `07-pipeline/run7-cleanup/` | Plan 0/0/27, apply 27 destroyed, state vacío, resumen de limpieza | E08 |
| `E01_diagrama.png` | Diagrama de implementación con IDs reales (fuente en `u3/E01_SENALES.md`) | E01 |
| `portal-actions.jsonl` | Llamadas a `/api/load`, `/api/fault`, `/api/close` (con los 409 "otro backend") sin token | E05, E06 |

Columnas de `cloudwatch_1min.csv`: `cpu_asg` (media del grupo, la que usa target tracking),
`cpu_<id-instancia>` (por instancia, columna nombrada con el ID real), `desired`, `inservice`, `pending`, `healthy`/`unhealthy` (destinos),
`requests`, `target_5xx`. Integridad: `SHA256SUMS`.
