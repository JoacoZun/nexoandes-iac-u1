# Verificación local AWS U3

1 de diciembre de 2026, feat/nexoandes-u3; base U2 fc2672d. Todo es código y prueba
local/sintética. **Sin AWS/Azure, init remoto, apply/destroy, token, commit o push.**
La sesión solo consultó documentación pública primaria y metadata pública del
release actionlint para confirmar nombres de archivos; nunca cuentas cloud.

## Resultados

| Control | Resultado |
|---|---|
| SHA de materiales docentes | README y plantilla U3 intactos; mismo SHA del registro inicial |
| Lock AWS | Copia independiente byte a byte del lock U2, AWS 6.42.0; preservado |
| fmt -check -diff -recursive | PASS en u3/ incluyendo AWS |
| init -backend=false -input=false -lockfile=readonly | PASS; módulos locales y provider desde paquete ya disponible U2, sin usar state U2 ni descargar otro provider |
| validate | PASS en u3/ y u3/aws |
| Tests Terraform | 8 expresivos puros + 8 AWS mock plan-only = 16 PASS |
| Regresión Python | 22 PASS, incluidos subcasos negativos y clientes falsos; ninguna API real |
| Guard pure/HCL/YAML | PASS; rechaza providers reales en tests, command=apply, IAM/objetos token, ignore amplio y módulos externos |
| TFLint 0.61.0 | PASS, preset Terraform recomendado, sin plugins externos AWS descargados |
| actionlint 1.7.7 | PASS en los dos workflows U3; shellcheck adicional deshabilitado por no disponer de él localmente |
| Checkov 3.2.495 | 21 checks PASS, 0 FAIL, 0 skip del perfil explícito u3/.checkov.yml; no es el catálogo completo |
| Roundtrip Terraform base64gzip | PASS; fixture puro 36011 bytes renderizados, 12199 gzip (<16384), 16268 caracteres base64; plantilla docente exacta |
| Shell syntax | bash -n sobre bootstrap y script de aislamiento, sin ejecutarlos |

Los tests AWS comprueban etapas sin ASG previo al token, bucket separado/cifrado y
PAB completo, topología, perfil, IMDSv2/gzip, CPU target tracking con scale-in,
salud ELB, panel/alarma, rechazo de token ausente, autorización ausente, exceso de
capacidad global, bucket igual al backend y HTTP 0.0.0.0/0. El guard estático exige
ignore_changes limitado a desired_capacity; no se probó deriva contra un ASG real.

Los tests Python inyectan FakeAWS y respuestas HTTP sintéticas. Comprueban inventario
incluyendo detenidas, otro ASG activo, token solo por metadata, rechazo sin workflow
manual, revisión protegida, planes destructivos/IAM, baseline con build erróneo o TG
unhealthy, y conservación de intentos fallidos de arranque. Ningún test invoca live
con autorización ni ejecuta CLI AWS, bootstrap, inyección de falla o carga.

## Reproducción y alcance

Requisitos disponibles en esta sesión: Terraform portátil 1.16.6, Python local con
python-hcl2 8.1.4 y PyYAML 6.0.3 para guards, actionlint, TFLint y Checkov ya instalados.
No se instalaron dependencias nuevas. Checkov usa entorno separado para no mezclar
su fork hcl2 con el guard. En CI se separan mediante venv y requirements-ci.txt.

Inicialización local AWS de esta sesión: `terraform -chdir=u3/aws init -backend=false
-input=false -lockfile=readonly -plugin-dir=RUTA_ABSOLUTA_AL_PROVIDER_CACHE_EXISTENTE`.
El CLI reportó paquete de mirror local como unauthenticated; no se omitieron hashes:
se usó el lock existente y se comprobó que U2 y U3 conservan exactamente sus bytes.
La distribución oficial/verificación registry se ejecutará con lock readonly en CI.

Desde raíz, con dependencias disponibles:

```text
python -B u3/scripts/check_local_safety.py
python -B u3/scripts/check_aws_safety.py u3/aws
python -B u3/scripts/check_workflows.py
terraform -chdir=u3 fmt -check -diff -recursive
terraform -chdir=u3 validate -no-color
terraform -chdir=u3/aws validate -no-color
terraform -chdir=u3 test -no-color
terraform -chdir=u3/aws test -no-color
python -B -m unittest discover -s u3/tests -p "test_*.py" -v
actionlint -shellcheck= .github/workflows/u3-ci.yml .github/workflows/u3-deploy.yml
tflint --chdir=u3/aws --recursive --config=RUTA_ABSOLUTA/u3/.tflint.hcl
checkov --config-file u3/.checkov.yml
```

Primero guards; test AWS solo con mocks. No ejecutar deployment.py plan/apply/archive
localmente: son ramas de código reservadas al workflow manual autorizado futuro.
No se ejecutó Terraform plan CLI en esta preparación, solo runs internos mock de
terraform test y console del root puro para verificar compresión.

## Incidencias locales corregidas

Durante construcción se corrigieron sintaxis de bloque anidado S3, uso de one() para
sets, atributos mock ARN/IDs antes desconocidos, una expectativa negativa redundante,
un preset TFLint no disponible y el path de imports del Python embebido. Después se
repitieron controles afectados hasta PASS. Ninguna corrección modificó U1/U2 o la
plantilla docente ni ocultó fallos cloud.

## Lo que NO queda verificado

- IAM/PassRole/perfil y dos service-linked roles existentes; si faltan, detener.
- API S3 condicional efectiva del perfil, contenido válido de operator.json y salida
  apt/PyPI/APIs del bootstrap. HeadObject no certifica esos permisos o contenido.
- AMI, región/AZ, tipo, cuota vCPU, máximo físico, costos, presupuesto o sesión reales.
  Contabilizar EC2/EBS, ALB/IPv4 públicas, S3, métricas/alarmas/panel y detailed monitoring.
- Required reviewers/Environment, secrets o ejecución real de GitHub. El namespace
  fail-closed Linux se preparó con patrón U2 pero no puede validarse desde Windows.
- Crecimiento/reducción, remediación automática, respuesta de cada backend, continuidad,
  tiempos y limpieza U3. Los valores de fixtures no son un ensayo aprobado ni viable
  por sí mismos. El observador de experimentos U3 aún necesita adaptación completa.
- Actualizar LT no reemplaza instancias. El workflow inicial rechaza deletes y no
  ejecuta un rollout; cambios posteriores de build requieren mantenimiento autorizado.
- No hay rollback/destrucción automática de contingencia. Un apply fallido puede
  dejar infraestructura/costos; replanificar con autorización y no forzar locks.

El resultado es infraestructura y workflow preparados para revisión. No demuestra
que se pueda desplegar con las restricciones reales del Learner Lab.
