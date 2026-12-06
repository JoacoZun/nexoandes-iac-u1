# Plan de evaluación U3 CE1 a CE8

Actualización 1 de diciembre de 2026: infraestructura AWS y workflow manual
implementados localmente, con controles offline; ver aws/README.md y su validación.
No se ejecutaron pruebas reales, gate remoto ni deploy. CE2/CE3/CE5 cuentan con código
preparado, pero su configuración desplegada y CE4/CE6 operacionales siguen pendientes.

Referencia: enunciado y rúbrica U3 recibidos el 30 de noviembre de 2026. Máximo
100 puntos. Condiciones de esta tabla son un plan de verificación, no evaluación
aprobada ni logro acreditado. X=8/a008/c50; c50 conserva equivalencia asumida.

| CE y máximo | Implementación requerida | Prueba real necesaria | Evidencia esperada | Condición de aprobación del logro |
|---|---|---|---|---|
| CE1 Arquitectura y clasificación, 10 | Diagrama fiel a código, demanda/salud/función y matriz de fuentes, unidad, dimensiones, agregación, periodo, criticidad e impacto; separar alarma y acción | Contrastar señales elegidas con recursos y decisiones realmente configurados | E01, arquitectura y matriz justificadas | Componentes y flujos coherentes; propiedades y decisiones completas y fundamentadas, sin confundir CPU individual con media ASG |
| CE2 Monitoreo panel y detección, 15 | IaC/pipeline de métricas, detección, alarmas y panel; Portal U3 y cuatro controles con fuentes/fechas | Desplegar, observar panel y controles, contrastar datos con consultas independientes y vigencia | E03/E04: pipeline, fuentes, periodos, muestras, controles y rechazos | Monitoreo y panel operativos; ausencia de datos no se convierte en cero; controles funcionan con límites y datos comprobados |
| CE3 Política y viabilidad, 10 | Política de aumento/reducción compatible con generador CPU, capacidades y reservas, propiedad de desired por controlador | Comprobar inventario, vCPU, presupuesto/sesión y configuración antes de ensayos; plan docente autorizado | E02/E03: plan previo, autorización, policy/alarms, capacidad y tiempos | Señal, tiempos y aceptación justifican viabilidad; suma total <=6 con reserva y sin otro ASG activo; no fijar retrospectivamente umbral para convertir fallo en éxito |
| CE4 Autoescalamiento y balanceo ejecutados, 20 | Política realmente conectada a demanda, salida de carga acotada y scale-in previsto | Ensayo de carga separado: crecimiento automático y reducción al retirar carga; comprobar backend nuevos, balanceo y función | E05: carga/trial_id, CPU nativa, política/actividad ASG, capacidad, IDs, HTTP antes/durante/después | Cadena demanda→métrica→acción→capacidad→función acreditada; aumento y reducción previstos o adaptación equivalente previamente autorizada; sin desired manual |
| CE5 Diseño de remediación, 10 | Falla persistente 503, TG /health y ASG salud ELB; gracia/warmup/reserva/contingencia | Verificar integración y límites antes de inyección, incluyendo fin de gracia desde InService | E02/E03: configuración, controlador, plan de falla y autorización | Vínculo falla/señal/corrección preciso, capacidad transitoria viable y separación de inyección frente a reparación automática |
| CE6 Remediación ejecutada, 15 | Reemplazo autónomo por ASG de instancia afectada, sin compartir marcador de falla con sustituta | Ensayo de falla tras cerrar demanda y restaurar base; detectar unhealthy, acción automática, ID sustituto y función vía ALB | E06: fault_injected.injected_utc, salud, actividades, IDs, estado final, HTTP/versión/build e impacto | Corrección automática y capacidad/función recuperadas en límites autorizados; no atribuir respuesta de otra instancia a la sustituta ni reparar manualmente como éxito automático |
| CE7 Observación y coherencia final, 10 | Observador externo independiente, parser U3, plan posterior y diferencias legítimas de capacidad | Cubrir ambos ensayos completos y tramos previo/final autorizados; contrastar proveedor/HTTP y plan posterior | E05–E07: registros completos sin filtrar errores, UTC/trial_id, estado final y plan interpretado | /api/check HTTP 200, functional true, identity/app_version/build esperados al recuperar; ventanas y pérdidas declaradas; sin editar state o deshacer scale-out; Azure solo si un cambio lo afecta |
| CE8 Evidencias seguridad y cierre, 10 | Bitácora, referencia de commit/ejecución/ensayos, protección de state/token, limpieza de infraestructura/apoyos propios | Detener carga, conservar registros, cerrar ensayo tras comprobación y retirar por flujo autorizado; inventario final por regiones usadas | E01–E08, limpieza independiente, registros saneados, ZIP y ficha PDF | Trazabilidad reconstruible, fallos conservados, secretos protegidos y cierre comprobado o restricción autorizada; no recrear recursos para otra captura |

## Plan previo pendiente de aprobación

Antes de cada ensayo fijar por escrito: métrica/unidad/dimensiones/periodo y política,
inicial/mínimo/máximo, reserva justificada, procesos/intensidad/duración, warmup y
gracia, tiempos de detección/recuperación, endpoint/identidad/versión/build, degradación
admisible, cadencia HTTP/timeout/tolerancia de huecos, capacidad/salud/actividad,
observación previa/posterior, consumo estimado, sesión restante y contingencia.
No trasladar automáticamente ventana -60/+120 s, timeout o tolerancia U2 a U3.

La carga CPU de una sola instancia no asegura superar la media del ASG. El botón
no genera solicitudes ALB. Una política por solicitudes exige generador alternativo
documentado y autorizado. No forzar manualmente capacidad para acreditar CE4.

## Secuencia de evidencia sin inventar resultados

1. E01/E02: completar diseño y plan, obtener autorización. Hoy hay únicamente base
   local; faltan matriz operacional y parámetros docentes aprobados.
2. E03/E04: pipeline de apoyos; token fuera de Terraform; pipeline de base/panel;
   comprobar salud y función. Guardar commit, ejecución, plan/gate y build reales.
3. E05: un ensayo de demanda; conservar fallos y observar también reducción y base.
4. E06: otro ensayo de falla, posterior o en otra sesión restableciendo base;
   registrar quién detectó y quién corrigió. No adjudicar al ASG un reinicio systemd.
5. E07: comprobar endpoint/recursos/estado final, interpretar plan con capacidad
   gestionada por policy. Azure conserva U2/v1, sin redesplegar por cambiar etiqueta.
6. E08: registros depurados, cierre y limpieza. Eliminar token/control/eventos propios
   solo tras conservar evidencia sin secretos y según autorización; respetar backend.

No hay pruebas reales ejecutadas ni autorizaciones registradas en esta base.
Los mocks/contratos prueban configuración, no satisfacen CE4/CE6 operacionales.
Un bloqueo SCP se comunica antes cuando sea previsible. Solo una alternativa
previamente autorizada que demuestre el mismo logro puede reemplazar el mecanismo.

## Entrega futura

URL de repositorio, ZIP limpio y EVU3_APELLIDOS_NOMBRE.pdf; ficha breve con 8–10
conjuntos significativos, familias E01–E08 (E09/E10 complementarias si aportan).
Arial 12, títulos 14, 1,15, justificado y numeración; referencias APA 7 y declaración
de IA. Identificar familia/IL, UTC, fuente, commit/ejecución/trial_id/recursos y límites.
Ocultar cuenta/token, conservar IDs y correlaciones necesarios para U3; no repetir
la redacción total de IDs de las capturas U2 si impide verificar reemplazo.
