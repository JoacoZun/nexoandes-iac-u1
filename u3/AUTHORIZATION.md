# Permisos y autorizaciones pendientes

Actualización 1 de diciembre: el código y workflow manual ya están preparados,
pero todos los permisos/ensayos de este documento siguen sin verificarse en cuentas.
El preflight futuro consulta además ec2:DescribeImages, ec2:DescribeInstanceTypes,
ec2:DescribeAvailabilityZones, iam:GetInstanceProfile, iam:GetRole del service-linked
role ASG existente, buckets/cifrado/bloqueo público y HeadObject del operador.
Estas consultas no demuestran PassRole ni permisos efectivos del perfil EC2.
La creación exige EC2/red/ELB/ASG, S3/configuración, CloudWatch panel/alarma/policy,
rol de servicio ASG existente permitido y state/lock/planes propios. No se crea IAM.
Detalles de protección GitHub y credenciales temporales en aws/README.md; no se
presupone que existan Environments, reviewers, secrets, quotas o credenciales.

Estado al 30 de noviembre de 2026: **ninguna comprobación cloud realizada**. Estos
son requisitos a verificar mediante una tarea futura autorizada; no permisos
concedidos ni instrucciones para eludir restricciones. No generar tokens ahora.

## Gate del docente y Learner Lab

- Aprobar por adelantado ambos planes: generador, procesos/intensidad/duración,
  métrica/umbral/periodo, capacidad/reserva, warmup/gracia, cadencias y aceptación,
  degradación tolerada, detención por sesión/presupuesto y contingencia. Los máximos
  docentes 300 s, 70% y dos procesos no son valores automáticamente autorizados.
- Inventario independiente en ambas regiones, sin otro ASG con desired positivo;
  seis EC2 no terminadas totales incluyendo ajenas/transitorias. Validar cuota vCPU,
  tamaño/AMI, reserva, presupuesto y tiempo para scale-in/recuperación/cierre.
- Tratar SCP StartInstanceRefresh de U2 como antecedente. No probar límites ni usar
  otra API para eludirla. Si afecta un logro U3, documentar causa y obtener alternativa
  equivalente autorizada antes del ensayo. Un mock no sustituye acción automática.
- Confirmar interpretación `/api/check` local en paquete 0.1.1 frente al README que
  afirma dependencia S3; comprobar S3/panel por separado sin cambiar el artefacto.

## Identidades y acceso EC2

- Verificar cuenta/región y LabInstanceProfile existente, rol asociado y permiso
  efectivo `iam:PassRole` del principal de despliegue para el rol permitido. No crear
  roles, políticas o perfiles propios por defecto; no asumir que LabRole y el nombre
  del instance profile son intercambiables.
- Confirmar que ASG pueda lanzar, terminar y reemplazar según salud ELB, usar LT/TG
  y su rol de servicio autorizado. Un deny o ausencia de rol no se corrige creando
  IAM a ciegas. La aplicación no llama APIs de mutación EC2/ASG/ELB/CloudWatch.
- En el perfil EC2: `ec2:DescribeInstances`, `autoscaling:DescribeAutoScalingGroups`
  para ambas regiones soportadas, `elasticloadbalancing:DescribeTargetHealth` y
  `cloudwatch:GetMetricStatistics`, con alcance realmente permitido por el entorno.
- Verificar metadata IMDSv2 y coherencia de cuenta/región, arranque Ubuntu 24.04
  x86_64, salida HTTPS apt/PyPI y AWS. El paquete instala boto3==1.43.123; su descarga
  y soporte condicional se comprobarán al preparar la imagen, no se instalaron aquí.

## Coordinación S3 y secretos

- Crear mediante flujo autorizado un bucket privado, distinto del backend Terraform,
  misma cuenta/región configuradas, cifrado y bloqueo público. Verificar permisos
  del pipeline para crear/configurar/consultar/eliminar únicamente apoyos propios.
- En el perfil EC2, GetObject/PutObject/DeleteObject sobre el prefijo común, incluyendo
  `PutObject IfNoneMatch` y `DeleteObject IfMatch`. IAM efectivo y compatibilidad
  condicional deben comprobarse; el simulador/guard local no lo acredita.
- Preparar token aleatorio >=32 caracteres **solo en una tarea futura autorizada**
  y cargar operator.json privadamente antes de habilitar instancias. El enunciado
  permite esta carga fuera del pipeline. Nunca gestionarlo mediante un recurso
  Terraform de objeto: el contenido podría quedar en state/planes. No pedir ni
  mostrar el token en chat, GitHub, logs, user data o evidencias.
- En HTTP el token viaja sin cifrar. Acordar TLS autorizado o restricción estricta
  del entorno/CIDR; no abrir el Portal públicamente sin restricciones. GET muestra
  inventario/cuenta: depurar cuenta/token, conservar IDs de recurso necesarios.
- El bloqueo no caduca automáticamente. Si queda huérfano, comprobar con el docente
  fin de carga, capacidad y registros; no borrar active.json a ciegas. Cerrar ensayo
  no prueba retorno a la capacidad base ni aceptación funcional.

## Pipeline y observador

- Revisar y autorizar el workflow U3 propio ya preparado. No ejecutar deploy.yml U1: usa root, key y prefijos
  fase1. Reutilizar patrones de controles, plan protegido con SHA/commit/cuenta y
  caducidad, aprobación y aplicación del mismo plan, nunca su destino U1.
- Verificar GitHub Environment y revisores efectivos fuera del YAML, credenciales
  temporales Academy vigentes antes/después del gate y permisos mínimos. No asumir
  OIDC ni que existan secrets; no guardar claves en archivos del repositorio.
- Autorizar S3 de state/lockfile y planes protegidos: lectura/escritura de key propio,
  operaciones de lockfile incluyendo borrado y listado mínimo. Provider account guard
  no protege por sí mismo el backend. Coordinar exclusión mutua del state U3.
- Autorizar CloudWatch métricas/alarma/panel, políticas ASG y lectura independiente
  de actividades, salud, alarmas/muestras/capacidad; detailed monitoring si se elige
  tiene costo. No confundir alarmas de target tracking gestionadas por AWS con
  alarmas informativas sin acción.
- Adaptar observador U2 a esquema U3 y actividades ASG en vez de Instance Refresh.
  El HTTP, JSONL/CSV y las pruebas sintéticas son reutilizables; no sus cifras de
  ventana ni su aceptación U2 como valores autorizados U3.
- Antes de ensayos: confirmar 2xx funcional/identidad/build, base saludable y gracia
  desde InService. Separar carga y falla. No reparar manualmente y atribuir éxito al
  ASG; registrar cualquier intervención como contingencia. No usar End Lab como
  prueba de limpieza ni mantener infraestructura solo para la corrección.
