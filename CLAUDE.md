# Reglas NexoAndes U3 (obligatorias para cualquier asistente)

Proyecto: Evaluación Sumativa U3, IC106TICL. Alumno a008, X=8, curso c50 (equivalencia asumida).
Rama de trabajo: `feat/nexoandes-u3`. Código U3 en `u3/` y `.github/workflows/u3-*.yml`.
Uso de IA declarado en la ficha U3 (Claude, Anthropic).

## Prohibido sin aprobación explícita del usuario en el chat
- `git commit`, `push`, `merge`, cambio de rama, `rebase`, `reset`.
- `terraform apply/destroy/import/state` y cualquier operación AWS de escritura.
- Iniciar ensayos de carga o falla en el Portal.
- Modificar U1 (raíz, `modules/`) o U2 (`u2/`).
- Modificar `u3/templates/user_data_u3.sh.tpl` (SHA-256 `afff06ef…f4b1e6`) o `u3/templates/README_U3.md`.

## Siempre
- No inventar evidencia, resultados HTTP, actividad ASG, métricas, permisos ni autorización docente.
- Distinguir: código / tests locales / pipeline publicado / pipeline ejecutado / infraestructura
  desplegada / mecanismo automático observado / evidencia incorporada al paquete final.
- Los tests con `mock_provider` prueban contratos, no viabilidad en AWS.
- Nunca leer, imprimir ni guardar `operator.json`, credenciales, state ni planes binarios.
- No ajustar `desired_capacity` manualmente ni usar `StartInstanceRefresh`.
- Conservar los intentos fallidos con UTC, causa y decisión (`u3/BITACORA.md`).
- Comandos para el usuario en Git Bash (Windows).
- Si algo compromete CE4 o CE6, avisar de inmediato.

## Contexto
- `u3/AUDIT_2026-12-05.md`: hallazgos y estado real.
- `u3/E01_SENALES.md`, `u3/E02_PLAN_ENSAYOS.md`: diseño y plan sujeto a autorización docente.
- `u3/RUNBOOK.md`: paso a paso del laboratorio.
