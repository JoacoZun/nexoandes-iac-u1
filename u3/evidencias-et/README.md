# Evidencias del Examen Transversal (a008 · c50 · X=8)

Horas en UTC. El ID de cuenta y la IP del operador están reemplazados por `<cuenta>` y
`<ip-operador>`; los identificadores de recursos se conservan para la correlación. El token del
operador nunca se registra. Detalle cronológico en `../BITACORA_ET.md`; criterios declarados antes
de ejecutar en `../EXAMEN_ET.md`.

| Conjunto | Carpeta / archivo | Contenido |
|---|---|---|
| E01 | `01-base/`, `E01_diagrama_et.png` (+ `.dot`) | Instantánea de la base restaurada (17:48:31) y diagrama real del cambio |
| E02 | `capturas/pr*.png`, `capturas/run*.png`, `capturas/ci32_main.png` | PR, controles y ejecuciones del pipeline (incluidas las fallidas) |
| E03 | `02-refresh-INC-ET-001/`, `03-azulverde-et-INC-ET-002/`, `04-azulverde-et2/`, `05-final/` | Observador durante cada intento; continuidad del run #15; verificación final et (`et-final-02`). `05-final/descartadas-credenciales-canceladas/` = consulta fallida por credenciales canceladas (no es evidencia de ausencia) |
| E04 | `06-demanda/` | Ensayo 4e4817ef-db4b-4a06-acf8-eabb190107e6: HTTP, ASG/TG, actividades y métricas de 60 s |
| E05 | `07-falla/` | Ensayo f3032722-52d2-41c9-b5a0-dff51a707f26: A i-068fc1b15226f52b5 → B i-06e4718d4a844d156 |
| E06 | `capturas/run16_postplan.png` | Plan posterior 0/0/0, revisado y rechazado |
| E07 | `capturas/run17_*.png`, `08-inventario/` | Limpieza 0/0/27 e inventario final |
| — | `portal-actions-et.jsonl` | Acciones autenticadas del Portal (UTC, HTTP, respuesta), sin token |

Cada carpeta del observador contiene `http.jsonl` (cada muestra de /api/check), `aws.jsonl`
(ASG, TG, actividades, alarmas e inventario), `metrics.jsonl` (CloudWatch, solo datapoints
publicados), `watch_capacity.csv`, `watch_portal.csv`, `notes.jsonl` y, si se cerró con FIN,
`summary.json`.
