# Bitácora del Examen Transversal (a008 · c50 · X=8)

Horas en UTC. Se registran intentos fallidos, rechazos y decisiones; no se eliminan filas.

| UTC | Contexto | Observado | Decisión / impacto | Fuente |
|---|---|---|---|---|
| 2026-12-20 ~18:05 | Lectura del enunciado, rúbrica, orientaciones y paquete ET 1.0.0 | Plantilla `user_data_et.sh.tpl` SHA-256 `b3582fa6…8574e84`; README_ET `df378031…eb802` | Copiados byte a byte a `u3/templates/`; procedencia en `SOURCES.json` | `u3/templates/SHA256SUMS` |
| 2026-12-20 ~18:15 | Auditoría de solo lectura de la base | Infraestructura U3 retirada (run #7, 2026-12-11); base de código `8fa3413` | Restablecer base desde `main` y registrarla aparte del cambio | `u3/evidencias/06-inventario/final.json` |
| 2026-12-20 ~18:20 | Estrategia heredada de U2 | U2 usó Instance Refresh Rolling; en U2 `StartInstanceRefresh` devolvió **403 por SCP** (INC-U2-001, captura C15) | El estudiante elige mantener Instance Refresh como estrategia heredada; azul/verde queda como contingencia preparada | `u2/evidence/EVIDENCE_INDEX.md` |
| 2026-12-20 ~18:25 | Revisión del bootstrap ET | ET 1.0.0 omite la corrección de permisos del venv de U3 0.1.2. Reproducción offline: `Permission denied` al ejecutar `venv/bin/python` como `nexoandes`; con `chgrp`/`chmod` de 0.1.2 ejecuta | **Riesgo CE3/CE4**: sin corrección, ninguna instancia et quedaría sana | Reproducción local (sección 2 de `EXAMEN_ET.md`) |
| 2026-12-20 ~18:30 | Decisión del estudiante | No se espera respuesta docente | Adaptación de integración: MIME multipart (plantilla intacta + parte 2 con las dos líneas de 0.1.2) | `u3/modules/portal/files/et_venv_permissions.sh` |
| 2026-12-20 ~18:35 | Implementación offline en `feat/examen-et` | `release.json` (et, 40 %, 600 s/90 %/2), refresh con auto-rollback, contingencia azul/verde, pipeline que observa el refresh; 42 pruebas Python OK; formato HCL OK (hclwrite) | `terraform validate/test`, TFLint, actionlint y Checkov quedan para el CI del PR | CI del PR |
