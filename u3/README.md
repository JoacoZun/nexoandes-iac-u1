# NexoAndes U3 base local

**Examen Transversal (2026-12-20):** el cambio hacia la versión `et` (paquete docente ET 1.0.0,
objetivo de CPU 40 %, Instance Refresh heredado, contingencia azul/verde y adaptación de
permisos del venv) se analiza y declara en [EXAMEN_ET.md](EXAMEN_ET.md); los resultados reales,
en [BITACORA_ET.md](BITACORA_ET.md). El parámetro funcional versionado está en
[aws/release.json](aws/release.json).
Resultado (2026-12-25): versión `et` publicada por azul/verde (run #15, commit `58cfcab`, ASG
`…-aws-asg-et2`), ensayos de demanda y falla, plan posterior 0/0/0 y limpieza 0/0/27. Evidencias en
[evidencias-et/](evidencias-et/README.md); ficha `EXAMEN_IAC_ZUNIGA_CASTRO_JOAQUIN.pdf` (entregada en EVA).

**Actualización 1 de diciembre de 2026:** se añadió infraestructura AWS independiente
en [aws/](aws/README.md), con ASG/ALB/TG, S3 coordinación, perfil existente configurable,
CloudWatch y target tracking; workflows U3 de controles y despliegue manual preparado.
No se ejecutó cloud. Los párrafos siguientes describen específicamente el root puro
`u3/` original, que continúa sin providers/recursos. Los guards AWS se ejecutan por
separado antes de cualquier test. Ver aws/VALIDATION_AWS.md para resultados actuales.

Preparación iniciada el 30 de noviembre de 2026 en `feat/nexoandes-u3`, a partir de la
arquitectura U2 del commit `fc2672d`. El root puro **u3/** contiene expresiones,
contratos, documentación y pruebas sintéticas, sin providers, recursos, data sources,
imports ni backend remoto. El root **u3/aws/** sí declara infraestructura futura y
backend parcial; no se ha desplegado. No importa roots o estados de U1/U2.
Los materiales docentes son
fuentes del contrato; no constituyen autorización para ejecutar sus acciones ahora.

## Identidad y estado

- X=8 ratificado en el proyecto; student=a008 derivado. course=c50 conserva la
  equivalencia asumida con sección 50, sin inventar una confirmación documental.
- Build y versión funcional son obligatorios y no tienen defaults reales. La
  versión del paquete docente `0.1.2` es distinta de `app_version`.
- Propuesta de key FUTURO: `u3/c50/a008/aws/terraform.tfstate`, distinto de
  `fase1/terraform.tfstate` y `u2/c50/a008/aws/terraform.tfstate`. No está configurado
  ni inicializado remotamente. Console/init usan únicamente metadata local de u3/.
- S3 de coordinación será un bucket privado distinto del backend. El fixture con
  cuenta `000000000000` y nombres `synthetic-*` no identifica recursos reales.
- Azure se conserva en `u2/azure`, Portal v1 y fase U2; no se modifica ni despliega.

## Estructura y contrato

| Ruta | Uso |
|---|---|
| `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf` | Composición pura e identidad |
| `modules/portal/` | `templatefile` y `base64gzip`, sin ejecutar bootstrap |
| `portal_config.schema.json` | Contrato cerrado de los 16 campos docentes |
| `templates/` | README y plantilla oficiales intactos, hashes y procedencia |
| `examples/` | Fixtures exclusivamente sintéticos, sin tokens |
| `scripts/` y `tests/` | Guard local, validación de configuración y pruebas |
| `ARCHITECTURE.md` | Componentes reutilizables y composición futura |
| `AUTHORIZATION.md` | Permisos y gates que siguen pendientes |
| `EVALUATION_PLAN.md` | CE1–CE8, pruebas reales, evidencias y aceptación |

El JSON incluye identidad, build, versión, cuenta, región, nombre estable ASG, ARN
Target Group, bucket/prefijo, límite 6, reserva y máximos de carga/CPU/procesos. No
incluye token, contraseña ni credenciales AWS. `student` deriva de X; el prefijo
común debe comenzar por `na-u3-c50-a008/`. Todos los backends usarán ese prefijo.

La plantilla recibe **solo** `portal_config_b64`. `base64gzip` se aplica al shell
completamente renderizado: el output se utilizará directamente como `user_data` de
un futuro Launch Template, sin otro base64. Se comprueban bytes gzip antes de base64,
estrictamente menores de 16384. El contenido descomprimido supera ese límite.
No se ejecutan apt, pip, systemd, boto3, metadata ni acciones del Portal en los tests.

## Validación local reproducible

Requisitos: Terraform 1.16.6, Python 3, Bash y las dependencias fijadas en
requirements-ci.txt para el guard HCL y YAML de la suite ampliada. Los contratos
puros usan stdlib; esta sesión reutilizó dependencias ya disponibles, sin instalar
nuevas. Desde la raíz del repositorio con esas dependencias disponibles:

```text
python -B u3/scripts/check_local_safety.py
python -B u3/scripts/validate_config.py u3/examples/portal_config.synthetic.json
python -B -m unittest discover -s u3/tests -p "test_*.py" -v
terraform -chdir=u3 fmt -check -diff -recursive
terraform -chdir=u3 init -backend=false -input=false -lockfile=readonly
terraform -chdir=u3 validate -no-color
terraform -chdir=u3 test -no-color
python -B u3/scripts/verify_terraform_render.py --terraform RUTA_AL_CLI_INSTALADO
bash -n u3/templates/user_data_u3.sh.tpl
```

En este equipo puede usarse `.tools/terraform/1.16.6/terraform.exe`. Si falta
`diff.exe`, agregar `C:\Program Files\Git\usr\bin` solo al PATH del proceso.
Para eliminar comprobaciones de actualización: `CHECKPOINT_DISABLE=1`; no se
necesitan perfiles ni credenciales. No añadir `-plan` a console.

El preflight inspecciona la base actual y exige ausencia de bloques cloud y módulos
externos, ocho runs `command=plan` puramente expresivos y hashes docentes correctos.
Es un guard estático específico, **no un parser HCL completo ni un aislamiento de
red**. El CI U3 ya está preparado; su aislamiento Linux no se ejecutó desde Windows.
No debilitar los guards U2 para admitirla.
Al incorporar infraestructura real habrá que revisar provider/mocks/aislamiento antes
de ejecutar test; los tests actuales no autorizan un plan CLI o un despliegue.

`verify_terraform_render.py` usa console local para leer el resultado real de
Terraform. Descodifica base64, exige cabecera gzip, descomprime y valida JSON,
interpolación única, contenido inalterado, tamaño y hash. Solo imprime un resumen,
nunca el payload completo. Los tests Python prueban la sintaxis del Python embebido
y únicamente sus funciones puras de validación extraídas, sin importar el servicio.

El validador stdlib soporta el subconjunto usado del esquema JSON, no todos los
constructos de JSON Schema. También verifica relaciones cuenta/región/TG, identidad
y prefijo. Terraform convierte objetos tipados y puede descartar claves extra:
validar primero cualquier JSON bruto con el validador cerrado para rechazar secretos.

## Integridad y discrepancia docente

`templates/SHA256SUMS` y `templates/SOURCES.json` registran los bytes recibidos.
La plantilla SHA-256 es
`afff06ef9956693922e8b3ea052be8a99bb3b6cdc8dbcde83f90b1259bf4b1e6`.
Las reglas `.gitattributes` de templates/ evitan conversión de fin de línea de los
dos materiales. No se modifica la lógica docente para resolver discrepancias.

El README oficial, apartado Dependencia de S3, dice que `/api/check` consulta S3.
La plantilla 0.1.1 implementa `functional_check` local sin S3, coherente con el
enunciado U3. `/api/status` sí consulta coordinación/panel. Conservar esta diferencia
y consultar al docente antes de fijar aceptación; HTTP 200 funcional no prueba S3.

## Límites de esta entrega local

No hay infraestructura U3 desplegada, perfil asociado a una EC2 U3, bucket/token
preparados ni remediación ejecutada. Backend y workflow están preparados en código,
sin inicialización remota o ejecución. Los outputs `readiness` del root puro son
false deliberadamente. No hay evidencias operacionales U3. No copiar fixtures a
un despliegue. Las cargas, tiempos, capacidad y reserva requieren aprobación previa;
los valores de tests son técnicos/sintéticos, no un plan autorizado.

El pipeline U1 existente trabaja sobre fase1 y no se reutiliza sin adaptar root,
state, inputs y gates. El CI U2 solo valida offline. Una recuperación U2 no acredita
remediación automática U3; la SCP de StartInstanceRefresh no prueba permiso o
denegación de reemplazo por salud ELB. Ver AUTHORIZATION.md.

## Uso de IA y referencias

Codex asistió la revisión de materiales y código U2, creación de contratos y pruebas
offline y documentación. El estudiante debe revisar y explicar el resultado. No se
generaron tokens, resultados cloud ni autorizaciones ficticias.

- Instituto Profesional San Sebastián. (s. f.). *Evaluación Sumativa U3* [Material docente local].
- Instituto Profesional San Sebastián. (s. f.). *Rúbrica Evaluación U3* [Material docente local].
- Instituto Profesional San Sebastián. (s. f.). *README_U3 y user_data_u3.sh.tpl, paquete 0.1.2* [Material docente local, actualizado el 8 de diciembre de 2026].
- Proyecto NexoAndes. (2026). *Implementación U2, commit fc2672d*. https://github.com/JoacoZun/nexoandes-iac-u1/commit/fc2672dd43047ce41afd3304d0d11e04ecba6e59
