# Bitácora técnica U3

Registrar cada cambio, ejecución, ensayo, incidente y decisión con hora UTC. No borrar entradas
fallidas. Relacionar commit → ejecución de GitHub Actions → recurso → ensayo → controlador → resultado.

| UTC | Cambio o ensayo | Resultado observado | Decisión o restricción | Evidencia |
|---|---|---|---|---|
| 2026-12-05 ~16:00 | Auditoría en solo lectura de la implementación U3 local | 5 hallazgos críticos (C1–C5) y 5 altos (A1–A5); plantilla docente intacta | Corregir antes de desplegar; ver AUDIT_2026-12-05.md | AUDIT_2026-12-05.md |
| 2026-12-06 ~02:30 | Correcciones C2, C3, A3, A4, M1; observador; E01/E02 | 31 pruebas Python PASS en Linux; Terraform pendiente en equipo local | Sin commit; validar localmente | AUDIT_2026-12-05.md |
| | Envío de la solicitud docente | | | |
