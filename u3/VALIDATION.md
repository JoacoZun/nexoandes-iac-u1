# Validación local de la base U3

Registro histórico de la base pura del 30 de noviembre. Para la ampliación AWS del
1 de diciembre, ver [aws/VALIDATION_AWS.md](aws/VALIDATION_AWS.md): 16 runs Terraform,
22 tests Python, guards, TFLint, actionlint y perfil Checkov. CI/despliegue real aún
no ejecutados; U1/U2 no modificados.

Fecha: 30 de noviembre de 2026. Rama `feat/nexoandes-u3`, base `fc2672d`.
Resultados locales con Terraform 1.16.6 y Python stdlib. No evidencian permisos,
cuota, disponibilidad cloud, despliegue, carga, escalamiento o remediación.

| Control | Resultado |
|---|---|
| Presencia de branch/materiales y worktree inicial | Rama correcta; sin cambios previos |
| Preflight local | PASS; ningún provider, recurso, data source, backend remoto o módulo externo; ocho runs puramente expresivos |
| SHA-256 de los dos materiales | PASS; copia byte a byte desde Descargas, sin cambios |
| Esquema JSON y relaciones entre campos | PASS; fixture explícitamente sintético |
| Tests Python | 10 PASS, incluyendo subcasos inválidos, límites, propiedades extra/secretos y compatibilidad con el validador puro docente |
| fmt y fmt -check -diff -recursive | PASS, solo u3/ |
| init -backend=false -input=false -lockfile=readonly | PASS; solo módulo local; ningún provider descargado |
| validate | PASS |
| terraform test | 8 PASS, 0 FAIL; cada run usa command=plan sobre expresiones sin infraestructura |
| Console local y roundtrip gzip real de Terraform | PASS; sin -plan, sin conexión a backend remoto |
| bash -n sobre plantilla docente | PASS; no ejecuta shell, apt, pip, servicio o metadata |
| git diff --check | PASS; U1/U2 sin cambios; los archivos U3 nuevos no están staged |

## Runs Terraform

1. identity_and_separate_state
2. render_and_compress
3. technical_maxima_are_not_authorization
4. invalid_x_rejected
5. invalid_course_rejected
6. token_like_build_rejected
7. invalid_settings_rejected
8. invalid_version_rejected

Los tests negativos solo comprueban rechazo de entradas. Los máximos del fixture
no son una autorización docente. `token_like_build_rejected` valida formato de build,
no es un detector universal de secretos; el esquema cerrado rechaza campos token.

## Renderizado completo comprobado

Fixture `examples/offline.tfvars.example` e identidad X=8/a008/c50:

- Shell completamente renderizado por templatefile: **36011 bytes UTF-8**.
- Payload gzip producido por base64gzip, antes de base64: **12199 bytes**.
- Texto base64: **16268 caracteres**.
- Límite comprobado: gzip estrictamente menor de **16384 bytes**; margen 4185.
- Cabecera gzip correcta; descompresión íntegra; JSON interno compatible con esquema;
  exactamente una interpolación; SHA del renderizado coherente con output Terraform.
- No se guardó ni ejecutó el payload; no se generó token ni se instaló boto3.

Estas cifras corresponden al fixture, no a datos reales. Una futura configuración
real debe pasar la misma comprobación, sin asumir el tamaño de la plantilla sola.
El test de máximos técnicos también queda bajo el límite, sin autorizar un ensayo.

## Archivos de ejecución y límites

Init solo preparó `.terraform/modules/modules.json` en u3/, ignorado por Git. Este
root no requiere `.terraform.lock.hcl` porque no tiene providers. No se copiaron
locks, metadata o estados de U1/U2; la futura infraestructura deberá fijar providers
y crear locks propios. Las reglas locales ignoran state/planes/token/resultados.

Se corrigió un falso positivo inicial del guard: un campo informativo `source` de
Azure se renombró a `inherited_root`, sin permitir módulos externos. Después se
repitieron preflight, Python y las validaciones Terraform con éxito. Los materiales
docentes permanecieron intactos durante todo el proceso.

No se probó el aislamiento Linux de un futuro CI U3, ni se comprobó en AWS el
perfil, AMI, APIs S3 condicionales, pipeline, salida, monitoreo, costos o acciones
ASG. Ver AUTHORIZATION.md y EVALUATION_PLAN.md para los gates pendientes.
