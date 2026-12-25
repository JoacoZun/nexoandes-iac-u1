# RUNBOOK U3 — Paso a paso del laboratorio

Comandos para **Git Bash** en `C:\Users\zunig\OneDrive\Desktop\nexoandes-iac-u1`.
Cada fase termina con un control: si falla, **no avanzar**. Se anota en `u3/BITACORA.md` y se
consulta. Perfil AWS CLI: `nexoandes-u2`. Nunca pegar credenciales ni el token en el chat.

```bash
cd ~/OneDrive/Desktop/nexoandes-iac-u1
```

---

> **Regla de sesión (clase del docente):** si la sesión de 4 h termina o se reinicia el laboratorio,
> **antes de cualquier pipeline** se ejecuta el preflight. Las instancias pueden seguir existiendo y
> contar para el límite de seis: nunca relanzar a ciegas.

## Fase 0 — Revisión y validación local (sin AWS)

1. Revisar los cambios:
   ```bash
   git status --short --untracked-files=all -- u3 .github CLAUDE.md .claude .gitignore
   ```
2. Validaciones completas. Usa tu Terraform 1.16.6 y TFLint locales; si están en `.tools`, antepone su ruta:
   ```bash
   python -m pip install -r u3/requirements-ci.txt
   python -B u3/scripts/check_local_safety.py
   python -B u3/scripts/check_aws_safety.py u3/aws
   python -B u3/scripts/check_workflows.py
   python -B -m unittest discover -s u3/tests -p 'test_*.py' -v
   terraform -chdir=u3 fmt -check -diff -recursive
   terraform -chdir=u3 init -backend=false -input=false -lockfile=readonly
   terraform -chdir=u3/aws init -backend=false -input=false -lockfile=readonly
   terraform -chdir=u3 validate && terraform -chdir=u3/aws validate
   terraform -chdir=u3 test && terraform -chdir=u3/aws test
   python -B u3/scripts/verify_terraform_render.py --terraform "$(command -v terraform)"
   tflint --chdir=u3/aws --recursive --config="$PWD/u3/.tflint.hcl"
   ```
   **Control**: todo PASS. Guarda la salida en `u3/local/validacion-<fecha>.txt`.
3. Enviar `u3/SOLICITUD_DOCENTE.md` al docente (EVA o correo) y registrar la hora en la bitácora.

## Fase 1 — Credenciales y preflight de solo lectura

1. En Learner Lab: **Start Lab**, esperar el círculo verde, **AWS Details → AWS CLI: Show**.
   Copiar el bloque en `~/.aws/credentials`, bajo el encabezado `[nexoandes-u2]` (reemplaza las anteriores).
2. Ejecutar:
   ```bash
   bash u3/scripts/preflight_readonly.sh nexoandes-u2 us-east-1
   ```
3. **Control**:
   - todas las líneas en `OK`;
   - EC2 no terminadas en ambas regiones ≤ 1;
   - ningún otro ASG con capacidad deseada > 0;
   - existe un AMI Ubuntu 24.04;
   - créditos T3 conocidos;
   - existe un bucket backend U2 reutilizable.

   Pásame `status.tsv` y los valores sin el ID de cuenta.

## Fase 2 — Git y GitHub

1. Commit y push (decisión tuya):
   ```bash
   git add u3 .github/workflows/u3-ci.yml .github/workflows/u3-deploy.yml CLAUDE.md .claude/settings.json .gitignore
   git diff --cached --name-only | grep -Ei 'tfstate|tfplan|tfvars|operator|\.terraform/|local/' && echo "DETENER: archivo prohibido" || echo "OK sin archivos prohibidos"
   git commit -m "feat(u3): monitoreo, autoescalamiento, remediación, pipeline y observador"
   git push -u origin feat/nexoandes-u3
   ```
2. En GitHub, revisar que el workflow **U3 offline controls** termine en verde en la rama.
3. Abrir un PR `feat/nexoandes-u3 → main` y hacer merge con *merge commit* cuando CI esté en verde.
   El workflow manual solo aparece en Actions cuando existe en la rama por defecto. El PR es la
   revisión equivalente exigida.
4. **Visibilidad**: los entornos con revisores requeridos funcionan en repositorios públicos. Si
   el repositorio es privado, necesitas GitHub Pro (gratis con GitHub Student Developer Pack).
5. Configuración en **Settings → Environments**:
   - `nexoandes-u3-approved` → *Required reviewers*: `JoacoZun`. Dejar **sin marcar**
     *Prevent self-review*. *Deployment branches*: `feat/nexoandes-u3` y `main`.
   - `nexoandes-u3-planning` → sin reglas.
6. Secretos de repositorio en **Settings → Secrets and variables → Actions**:
   - `U3_AWS_ACCESS_KEY_ID`, `U3_AWS_SECRET_ACCESS_KEY`, `U3_AWS_SESSION_TOKEN`: los del bloque de
     Learner Lab. **Actualizar en cada sesión.**
   - `U3_DEPLOYMENT_JSON`: copia `u3/examples/u3_deployment.proposed.json` **fuera del repositorio**
     y completa:
     - la cuenta;
     - el AMI del preflight;
     - tu IP del preflight `/32`;
     - el bucket backend existente;
     - un sufijo aleatorio para el bucket de coordinación (`python -c "import secrets;print(secrets.token_hex(3))"`).

     Pega el JSON en el secreto y borra la copia.

## Fase 3 — Pipeline etapa `dependencies` (sin instancias)

1. **Actions → U3 authorized staged deployment → Run workflow**:
   - Branch `feat/nexoandes-u3`;
   - `stage = dependencies`;
   - `teacher_reference` = referencia de la solicitud o la autorización (p. ej. `EVA-2026-12-06-solicitud`);
   - marcar ambas confirmaciones.
2. Al terminar el job `plan`, revisar el plan privado (la ruta aparece en el resumen de la ejecución):
   ```bash
   aws s3 cp "s3://<BUCKET_BACKEND>/u3/c50/a008/plans/<RUN_ID>/<SHA>/review.txt" - --profile nexoandes-u2 | less
   ```
   **Control**: solo `create`, ningún `aws_autoscaling_group`. Luego, en la ejecución, **Review
   deployments → Approve** (antes de 45 min).
3. Registrar: URL de la ejecución, commit, hora UTC, resultado.

## Fase 4 — Token privado (fuera del pipeline, autorizado por el README)

```bash
mkdir -p ~/.nexoandes-u3 && chmod 700 ~/.nexoandes-u3
python -c "import json,secrets;print(json.dumps({'token':secrets.token_urlsafe(32)}))" > ~/.nexoandes-u3/operator.json
COORD=<BUCKET_COORDINACION>
aws s3 cp ~/.nexoandes-u3/operator.json "s3://$COORD/na-u3-c50-a008/control/operator.json" \
  --sse AES256 --content-type application/json --profile nexoandes-u2
aws s3api head-object --bucket "$COORD" --key na-u3-c50-a008/control/operator.json \
  --query '{bytes:ContentLength,sse:ServerSideEncryption}' --profile nexoandes-u2
python -c "import json;print(json.load(open('$HOME/.nexoandes-u3/operator.json'))['token'],end='')" | clip
```

- El último comando copia el token al portapapeles sin mostrarlo: guárdalo en tu gestor de contraseñas.
- **Nunca** lo pegues en el chat, el repositorio ni en capturas.

## Fase 5 — Pipeline etapa `portal` y base

1. Igual que la Fase 3, con `stage = portal`. En el plan deben aparecer `aws_autoscaling_group` y
   `aws_autoscaling_policy`. Aprobar.
2. El apply espera a que el ASG tenga 2 destinos sanos y verifica la base por API.
3. Obtener el endpoint y la base independiente:
   ```bash
   ALB=$(aws elbv2 describe-load-balancers --names na-u3-c50-a008-aws-alb --query 'LoadBalancers[0].DNSName' --output text --profile nexoandes-u2)
   echo "http://$ALB"
   python u3/scripts/observer.py snapshot --endpoint "http://$ALB" --label base-01
   aws cloudwatch describe-alarms --alarm-name-prefix TargetTracking-na-u3-c50-a008-aws-asg \
     --query 'MetricAlarms[].{n:AlarmName,periodo:Period,eval:EvaluationPeriods,puntos:DatapointsToAlarm,umbral:Threshold}' \
     --output table --profile nexoandes-u2
   ```
4. **Control**:
   - 2 InService/Healthy;
   - 2 destinos healthy;
   - `/api/check` 200 con `functional: true`, `build` = commit y 2 identidades distintas.

   Medir el bootstrap: inicio y fin de las actividades de lanzamiento.
   Abre `http://$ALB` en el navegador y el dashboard `na-u3-c50-a008-operations` (capturas para E03/E04).
5. Pásame el resumen del `snapshot` y la tabla de alarmas. Con eso confirmo la viabilidad antes del ensayo.

## Fase 6 — Ensayo de demanda (solo con autorización docente)

1. Terminal 1:
   ```bash
   python u3/scripts/observer.py watch --endpoint "http://$ALB" --label demanda-01 --minutes 75
   ```
2. Mantener abierto también el CSV `watch_capacity.csv` de la carpeta de observación (se actualiza en vivo). Esperar 5 min de base. En el Portal:
   - pegar el token y marcar la revisión previa;
   - **Generar carga** con 300 s, 70 %, 2 procesos;
   - confirmar la instancia;
   - copiar el `trial_id` del resultado.

   En la terminal 1 escribir `load_started trial_id=<id> instance=<i-...>` y Enter.
3. No tocar la capacidad. Observar el aumento (≈ 5 min), la nueva instancia, el fin de carga
   (`load_stopped`) y la reducción (≈ 20–40 min). Marcar notas en cada hito.
4. Con 2/2 estables durante 5 min: **Cerrar ensayo tras verificar** (`CIERRE VERIFICADO`). Esperar
   el fin del observador o pulsar Ctrl+C.

## Fase 7 — Ensayo de falla (separado)

1. Esperar a que la instancia más nueva lleve más de 420 s desde InService (ver actividades).
   Hacer un `snapshot` con la etiqueta `base-falla`.
2. Terminal 1:
   ```bash
   python u3/scripts/observer.py watch --endpoint "http://$ALB" --label falla-01 --minutes 40
   ```
3. En el Portal:
   - marcar la gracia verificada;
   - **Iniciar falla controlada**;
   - escribir `FALLA i-...` con el ID que muestra la página (si la solicitud llega a otra instancia, se rechaza: reintentar).

   Nota: `fault_injected trial_id=<id> instance=<i-...>`.
4. No intervenir. Observar el estado unhealthy, la actividad de reemplazo, la sustituta healthy
   y la terminación de la instancia afectada. Con 2/2 estables durante 5 min: cerrar el ensayo.

## Fase 8 — Verificación final, plan posterior y limpieza

1. Ejecutar `observer.py snapshot --label final` y lanzar el pipeline `stage = portal`. El job
   `plan` muestra las diferencias (se esperan cero). **Rechazar** el apply y registrar la decisión (E07).
2. Limpieza con el mismo pipeline: **Run workflow** con `stage = cleanup`.
   - El plan es un `plan -destroy` revisado: solo eliminaciones de recursos `module.infrastructure.*`. El pipeline rechaza cualquier otra acción.
   - Tras aprobarlo:
     1. destruye la infraestructura U3 (el ASG se reduce a 0 y espera);
     2. verifica que el state U3 quede vacío;
     3. archiva los registros del Portal **sin** `operator.json` en el backend privado (`.../coordination-archive/`);
     4. elimina el bucket de coordinación solo si tiene la etiqueta de propósito.
   - Nunca toca el backend ni recursos de U1/U2.
   - Antes, descargar los eventos a tu equipo:
   ```bash
   aws s3 sync "s3://$COORD/na-u3-c50-a008/control/events" u3/local/evidence/events --profile nexoandes-u2
   ```
3. Inventario independiente de cierre (E08), antes y después del `cleanup`:
   ```bash
   py -3 u3/scripts/final_inventory.py --label antes-cleanup
   # ... run cleanup aprobado ...
   py -3 u3/scripts/final_inventory.py --label final
   ```
   Cubre EC2, volúmenes, interfaces, IP elásticas, ASG, Launch Templates, ALB, Target Groups, VPC y red, security groups, alarmas (incluidas las de target tracking), paneles, el bucket de coordinación, el state final (conteo de recursos) y el backend con su bloqueo. Lo esperado al final es 0 en todas las categorías U3 y `state_resources_count` igual a 0.

## Fase 9 — Entregables

Ficha `EVU3_ZUNIGA_CASTRO_JOAQUIN.pdf` (E01–E08), ZIP limpio y URL con el commit evaluado.

---

## Calendario propuesto (entrega domingo 13)

| Día | Trabajo |
|---|---|
| Dom 6 | Fase 0, envío de la solicitud docente, Fase 2 |
| Lun 7 | Fases 1, 3, 4 y 5 (despliegue y base; sin ensayos) |
| Mar 8 – Mié 9 | Fases 6, 7 y 8 en una sesión, al recibir la autorización |
| Jue 10 | Reserva: repetición o contingencia |
| Vie 11 – Sáb 12 | Ficha PDF y ZIP |
| Dom 13 | Revisión final y entrega |
