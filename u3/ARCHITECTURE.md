# Arquitectura prevista U3

Actualización 1 de diciembre: el diseño AWS está implementado localmente en u3/aws
y su módulo de infraestructura, sin desplegar. Ver aws/README.md para etapas,
propiedad de desired, policy CPU, panel y límites efectivos del workflow preparado.
Este documento no constituye inventario cloud ni evidencia de operación.

Diseño, no inventario cloud. Identidad X=8/a008/c50, con curso asumido. Los recursos
U2 fueron retirados históricamente; no se consultó inventario actual. Reutilizar
patrones de código no significa reutilizar su state ni afirmar recursos existentes.

## Componentes y relaciones

1. Cliente/observador autorizado → ALB en dos subredes → Target Group instance HTTP
   80 `/health` → EC2 homogéneas gestionadas por ASG. VPC 10.8.0.0/16, subredes
   10.8.10.0/24 y 10.8.20.0/24 en AZ distintas autorizadas. El ASG gestiona EC2,
   no subredes. Route Table asociada a ambas, salida 0.0.0.0/0 hacia IGW.
2. SG ALB desde CIDR autorizados; SG EC2 solo desde SG ALB. Salida apt/PyPI/APIs
   por mecanismo autorizado; el patrón U2 usa IP pública + IGW. Sin NAT añadido
   implícitamente ni SSH requerido. AMI Ubuntu 24.04 x86_64 pendiente de verificar.
3. Launch Template: IMDSv2, EBS gp3 cifrado, bootstrap docente gzip y
   LabInstanceProfile autorizado. Su nombre ASG es una entrada estable; el TG puede
   crearse antes de LT. Evitar ciclo TG/ASG → LT → ASG.
4. Todas las instancias usan un bucket privado de coordinación separado del backend,
   con prefijo común `na-u3-c50-a008/control/`: operator.json privado, active.json,
   stop/, done/ y events/. El Portal obtiene credenciales por perfil, nunca por JSON.
5. CPU de EC2/ASG → política automática → controlador de capacidad. CloudWatch
   muestra demanda, desired/InService, salud de destinos y acciones. El panel del
   Portal es complementario y muestra CPU individual; no es la media de la política.
6. Falla docente persistente → `/health` 503 → TG unhealthy → ASG con salud ELB →
   reemplazo automático. No es Instance Refresh ni reinicio iniciado por operador.
7. Observador independiente conserva HTTP/identidad, métricas/alarma, actividades
   ASG y Target Health, tiempos UTC, trial_id y estado final. `/api/check` 200 con
   functional=true no demuestra coordinación S3; comprobarla por separado.
8. Azure permanece en código U2, Portal v1, sin redeploy por etiquetas U3.

## Decisiones pendientes

- Declarar inicial/mínimo/máximo y reserva de 1–3 posiciones con el docente. Cumplir
  `EC2 ajenas + máximo ASG + reserva <= 6` e `inventario actual + reserva <= 6`.
  Contar todas las no terminadas en us-east-1 y us-west-2, incluso detenidas.
  El paquete rechaza otro ASG con desired > 0. El máximo ASG no es límite global.
- Una carga afecta una instancia: con dos vCPU, un proceso al 70% produce
  aproximadamente 35% de esa instancia antes de otras cargas y menos en media ASG.
  No escoger target/periodos al azar ni forzar desired para simular escalamiento.
- Resolver monitoreo básico frente a detallado, costo, publicación/evaluación,
  warmup, gracia desde InService y duración de carga autorizada <=300 s. Consultar
  cada 60 s no habilita detailed monitoring ni genera nuevos datapoints.
- Terraform administrará configuración; el controlador administrará desired tras
  el despliegue. Una futura exclusión puntual de desired_capacity requiere revisión
  y prueba del plan posterior; no ocultar toda la deriva ni editar state.
- Mantener Instance Refresh desactivado fuera de un cambio explícitamente autorizado.
  El incidente SCP U2 permanece como antecedente, no como prueba de permisos U3.

## Orden del despliegue futuro

Pipeline de apoyos con ASG sin instancias → token por carga privada autorizada →
pipeline de base → verificación inicial → ensayo demanda y reducción → cierre y
base restablecida → ensayo falla y recuperación → coherencia y limpieza. Cada etapa
cloud queda bloqueada hasta cumplir AUTHORIZATION.md; esta base no la ejecuta.
