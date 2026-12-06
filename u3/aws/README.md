# Infraestructura AWS U3 implementada localmente

Actualización del 1 de diciembre de 2026 en feat/nexoandes-u3. Código implementado,
validado con mocks, **NO desplegado**. Ningún ID, endpoint u output es evidencia de
existencia. X=8/a008/c50; c50 conserva equivalencia asumida. No se alteró U1/U2.

## Reutilización y componentes

Se adaptaron copias de network/security/service del módulo U2 bajo
`modules/infrastructure`, manteniendo U2 intacto. No se llama a su ASG de capacidad
fija ni se importan sus estados. `REUSE_SOURCES.json` registra fuentes y hashes.
El módulo llama a `u3/modules/portal` para conservar la plantilla docente exacta y
base64gzip en una sola capa. Terraform/lock propios: 1.16.6 / AWS 6.42.0.

- VPC 10.8.0.0/16, dos subredes públicas /24 en AZ distintas, IGW, rutas y asociaciones.
- ALB HTTP y Target Group instance `/health`, matcher 200, checks 15 s, timeout 5 s,
  dos umbrales. SG ALB solo CIDR /24 o más restrictivos; SG EC2 solo desde SG ALB.
- Launch Template con Ubuntu 24.04 x86_64 verificado en preflight futuro, IMDSv2,
  EBS gp3 cifrado, IP pública/salida bootstrap y perfil existente configurable.
  No IAM roles/policies/profile nuevos. `instance_profile_name` no tiene default real.
  El ASG recibe además `asg_service_linked_role_arn` explícito de un rol de servicio
  YA existente. GetRole debe confirmarlo; no confiar en creación implícita por AWS.
  Preflight exige también AWSServiceRoleForElasticLoadBalancing existente, para
  evitar su creación implícita al crear ALB/TG. Si falta o GetRole se deniega, detener.
- ASG homogéneo On-Demand sin warm pool/MixedInstancesPolicy ni Instance Refresh.
  Salud ELB y gracia configurables detectarán la falla persistente del paquete.
  Cambiar el LT no inicia un rollout de instancias existentes; no se elude la SCP U2.
- Policy ASGAverageCPUUtilization target tracking con scale-in habilitado. AWS crea
  sus alarmas gestionadas. Min/max/LT quedan bajo Terraform; solo desired_capacity
  se ignora tras la creación, propiedad de la policy. No se oculta toda la deriva.
- Métricas de grupo cada minuto y detailed monitoring EC2 configurable, con costo
  pendiente de autorización. El dashboard usa CPU media del ASG (periodo 60/300 s
  según configuración), desired/InService/Pending/Terminating y salud de destinos.
  Enlaza actividades ASG; los registros de eventos reales deben capturarse aparte.
- Alarma UnHealthyHostCount Maximum >=1, dos periodos de 60 s, missing=missing.
  Es informativa y puede no dispararse antes de una recuperación rápida; **la
  corrección es por salud ELB del ASG**, no por esa alarma sin acción.
- S3 coordinación nuevo: público bloqueado en las cuatro opciones, ownership
  BucketOwnerEnforced, SSE-S3 AES256 y deny de transporte no TLS. force_destroy=false.
  Sin recursos S3 objeto ni contenido operator.json gestionados por Terraform.

Salida de bootstrap apt/HTTPS, PyPI y APIs AWS continúa siendo una dependencia real.
Puerto 80 y token en HTTP exigen CIDR estrictos y un entorno de laboratorio autorizado;
no se implementó TLS ni se presenta como aplicación pública segura de producción.

## Etapas y state

| Stage | Recursos | Condiciones |
|---|---|---|
| dependencies | Red, ALB/TG, S3 privado, LT y panel; **sin ASG ni policy** | Autorización, perfil e inventario verificados; parámetros reales, AMI/salida y backend propios |
| Fuera de Terraform | Carga privada de operator.json por mecanismo autorizado | Token >=32 caracteres; nunca Git/chat/tfvars/state/planes/evidencias; no generarlo ahora |
| portal | Crea ASG con capacidad inicial y policy | HeadObject previo comprueba existencia/cifrado, declaración del operador y gate; Portal valida contenido y permisos al arrancar |

La ausencia de ASG en dependencies evita el problema de ignorar desired=0 y luego
no lanzar al pasar a portal. En portal se crea con desired inicial; después lo gestiona
la policy. Volver a dependencies destruiría el grupo: el workflow **rechaza cualquier
delete/replacement** y no debe usarse para limpieza ni para volver atrás.

Backend S3 parcial sin bucket/key reales. El workflow fija
`u3/c50/a008/aws/terraform.tfstate`, encrypt=true y use_lockfile=true, con bucket
configurado/verificado explícitamente. Coordinación debe ser un bucket diferente.
Un key separado no prueba segregación IAM. No init remoto ni migraciones realizados.

## Capacidad y límites

Variables minimum<=initial<maximum, mínimo >=1, reserva entera 1–3. Se exige
`otras EC2 + maximum + reserva <=6`; preflight cuenta todas las no terminadas
(incluso detenidas/pending) en us-east-1 y us-west-2 y exige además
`inventario actual + reserva <=6`. Rechaza otro ASG con desired positivo.

La maintenance policy conserva 100% saludable y limita porcentaje máximo según la
reserva. Estos controles **no son un bloqueo global de cuenta ni garantía absoluta
del pico físico**: rebalanceos, operaciones solapadas o lanzamientos ajenos requieren
reserva docente justificada. No realizar ensayos si hay incertidumbre. vCPU, saldo y
tiempo de sesión se confirman manualmente; no se infieren de seis EC2 o de Terraform.

`examples/aws.synthetic.json` usa 2/2/3, reserva 2, target 25 y carga 60 s/30%/1 worker
solo como fixture de prueba. Puede NO generar CPU suficiente ni scale-out: no copiarlo
a un ensayo. El docente debe aprobar señal/target/publicación/evaluación/warmup,
carga y observación. Monitoreo básico 5 min puede ser inadecuado para cargas <=300 s;
consulta a 60 s no habilita detailed monitoring.

## Workflow real preparado pero no ejecutado

`.github/workflows/u3-ci.yml`: push/PR solo controles offline; init sin backend para
distribuir provider con lock; validate/test/regresión en namespace Linux fail-closed;
TFLint, actionlint con checksum oficial y Checkov estático de perfil explícito.
Guard HCL requiere AWS mock plan-only, bloquea IAM, data/provisioners/imports, recursos
fuera del alcance, proveedores alternativos/remapeados, Instance Refresh y estados
remotos fijos. Los scripts de despliegue no se ejecutan en CI.

`.github/workflows/u3-deploy.yml`: **solo workflow_dispatch**, sin push/PR/deploy
automático ni destroy. Controles → verificación de Environment → plan protegido →
aprobación requerida → revalidación → apply del plan exacto. Se rechazan reruns:
preparar nueva ejecución/plan tras un fallo. Concurrencia U3 fija sin cancelación.

Configurar fuera del código antes de autorizar:

1. Publicar/revisar la rama y habilitar el workflow según reglas de GitHub. No se
   hizo commit/push ni dispatch. Workflow manual puede requerir definición en la
   rama predeterminada antes de ser visible; no fusionar automáticamente para ello.
2. Environments `nexoandes-u3-planning` y `nexoandes-u3-approved`. En approved,
   required reviewers no vacíos, prevent_self_review=true y restricciones de ramas;
   deshabilitar bypass administrativo según política del proyecto. El preflight
   consulta la protección; 403/404/falta de reglas bloquea, nunca crea un Environment
   sin protección. Esa lectura puede necesitar autorización GitHub adicional.
3. Credenciales temporales existentes como secrets U3_AWS_ACCESS_KEY_ID,
   U3_AWS_SECRET_ACCESS_KEY y U3_AWS_SESSION_TOKEN en cada Environment. Sin OIDC
   asumido ni acceso IAM ampliado. No solicitar/guardar valores aquí.
4. Secret U3_DEPLOYMENT_JSON con las claves de `examples/aws.synthetic.json`,
   sustituyendo **todos** los recursos sintéticos por valores comprobados, idéntica
   en ambos Environments. No incluir stage/build/authorization/other_ec2_count:
   los suministra el workflow; no hay campo token. Course permanece c50 asumido.
   Usar Secret para enmascarar cuenta/CIDR/configuración en los logs de Actions,
   aunque el JSON no contiene credenciales AWS ni token de operador.
5. Referencia docente y casillas explícitas sobre permisos/cuotas/presupuesto/sesión.
   Son declaraciones del operador, no una comprobación automática completa de IAM.
   El backend compartido requiere permisos propios y perfil EC2 debe existir.
6. Reviewer accede al review.txt privado indicado en resumen y revisa alcance,
   stage y SHA. El plan/inputs/manifiesto se almacenan cifrados en
   `u3/c50/a008/plans/<run>/<commit>/`, nunca artifacts públicos.

Antes del plan y otra vez tras aprobación: STS/cuenta, dos AZ regionales disponibles,
AMI disponible x86_64 EBS,
nombre Ubuntu noble/24.04, raíz y tamaño, tipo compatible, perfil existente con rol
y service-linked role ASG existente,
inventario global, buckets/cifrado/owner/región; portal exige HeadObject del token.
No se lee ni registra contenido del token. No prueba GetObject del perfil EC2,
PassRole, permisos de escritura condicional o validez interna del JSON del token:
siguen siendo gates de AUTHORIZATION.md y del arranque.

Apply comprueba commit/run/stage/config/referencia, SHA de manifiesto/plan/vars,
edad <=45 min y credenciales/inventario frescos. Si cambia inventario ajeno, bloquea
y exige nuevo plan. Solo aplica el archivo aprobado; no recalcula un plan para aplicar.
Las credenciales pueden caducar esperando aprobación: la denegación se conserva,
no se intenta otro rol/API. No destruye automáticamente después de un error.

Tras aplicar: verifica bucket o espera hasta 10 min una base saludable con HTTP 200,
functional=true, paquete/identidad/build/versión y miembro saludable del ASG; conserva
intentos fallidos. Es baseline muestreado de un backend, no prueba de ambos ensayos,
continuidad ni respuesta de cada sustituta. Ejecuta plan posterior que no debe
revertir desired legítimo. Cualquier diferencia distinta de desired necesita revisión.

Los diagnósticos quedan en u3/local/pipeline ignorado y se intenta archivarlos en
S3 privado incluso ante fallo. Si credenciales/permisos fallan, pueden no recuperarse
tras retirar el runner: no afirmar archivo remoto exitoso. Objetos de revisión y
diagnóstico se limpian después por flujo autorizado; no se borran a ciegas.

## Validaciones locales y brechas

Ver VALIDATION_AWS.md. El provider se inicializó desde el paquete ya disponible en
U2, verificando su lock, sin operar ese root/state. No se contactaron cuentas cloud.
Windows no reproduce namespace Ubuntu ni protección/revisores de GitHub. Su ejecución
efectiva, SDK/egress, permisos, cuotas, costos y respuesta autónoma siguen pendientes.

Esta primera versión de workflow rechaza deletes y no realiza rollout de LT sobre
instancias ya existentes. Un build nuevo con ASG ya activo puede fallar el baseline
por servir build anterior: requiere estrategia de mantenimiento **autorizada**, no
habilitar Instance Refresh denegado ni trucar el resultado. No presentar el flujo
como despliegue ya probado. La limpieza/operación U3 y adaptación completa del
observador a ensayos son tareas siguientes autorizables.

Referencias primarias consultadas (sin acceder a cuentas):
- HashiCorp, provider AWS 6.42.0: https://github.com/hashicorp/terraform-provider-aws/blob/v6.42.0/website/docs/r/autoscaling_group.html.markdown
- HashiCorp, target tracking: https://github.com/hashicorp/terraform-provider-aws/blob/v6.42.0/website/docs/r/autoscaling_policy.html.markdown
- GitHub, Environments: https://docs.github.com/en/rest/deployments/environments
- AWS, rol ELB y creación implícita: https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/elb-service-linked-roles.html
