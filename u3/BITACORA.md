# Bitácora técnica U3

Registrar cada cambio, ejecución, ensayo, incidente y decisión con hora UTC. No borrar entradas
fallidas. Relacionar commit → ejecución de GitHub Actions → recurso → ensayo → controlador → resultado.

| UTC | Cambio o ensayo | Resultado observado | Decisión o restricción | Evidencia |
|---|---|---|---|---|
| 2026-12-05 ~16:00 | Auditoría en solo lectura de la implementación U3 local | 5 hallazgos críticos (C1–C5) y 5 altos (A1–A5); plantilla docente intacta | Corregir antes de desplegar; ver AUDIT_2026-12-05.md | AUDIT_2026-12-05.md |
| 2026-12-06 ~02:30 | Correcciones C2, C3, A3, A4, M1; observador; E01/E02 | 31 pruebas Python PASS en Linux; Terraform pendiente en equipo local | Sin commit; validar localmente | AUDIT_2026-12-05.md |
| 2026-12-06 ~03:00 | Push `599abc5` a `feat/nexoandes-u3` | GitHub Actions "U3 offline controls" #1 en verde (1 min 48 s) | CI U3 acreditado en Linux (Python 3.12); en Windows los guards Python no corren (Python 3.15 sin wheel PyYAML, DLL bloqueada por Control de aplicaciones) | Captura Actions |
| 2026-12-06 ~16:13 | PR #3 (U2) listo para revisión y fusionado | Merge `a80e7a3` en `main`; 8 checks PASS | Historia ordenada: U2 antes de U3; rama U2 conservada | PR #3 |
| 2026-12-06 ~16:20 | PR #4 (U3) | Falla el CI de U1 (TFLint recursivo): `local.name` sin uso en `u3/main.tf` | Se publica como `resource_prefix` (`2d91667`); 4 checks PASS; merge en `main` (`3c8f4af`) | PR #4 |
| 2026-12-06 ~16:35 | Entornos GitHub | `nexoandes-u3-approved`: revisor JoacoZun, sin bypass de administradores, ramas `feat/nexoandes-u3` y `main`; `nexoandes-u3-planning` sin reglas | Gate de aprobación manual explícito (repositorio individual) | Captura Environments |
| 2026-12-06 18:09–18:10 | Preflight de solo lectura (Learner Lab) | 0 EC2 y 0 ASG en us-east-1/us-west-2; LabInstanceProfile→LabRole; roles vinculados ASG/ELB existen; T3 `unlimited`; t3.micro 2 vCPU; backend U2 con PAB y AES256 | Ruta SSM de AMI no existe (ParameterNotFound): se usa `describe-images` de Canonical. `servicequotas:GetServiceQuota` denegado: se registra; rige el límite docente de 6 EC2 | `u3/local/preflight/20261206T180945Z` |
| 2026-12-06 ~18:18 | Generación del secreto `U3_DEPLOYMENT_JSON` | AMI `ami-0f3cf53976cd62294` (Ubuntu 24.04, 20261205); bucket de coordinación `na-u3-c50-a008-control-ff18f2` | Archivo local ignorado por Git | `u3/local/u3_deployment.json` (no versionado) |
| 2026-12-06 18:31 | Envío de la solicitud de autorización al docente (correo) | Pendiente de respuesta | Ensayos de carga y falla bloqueados hasta autorización; despliegue de dependencias sin ensayos | `SOLICITUD_DOCENTE.md` |
| 2026-12-06 ~18:36 | Commit `57c74bd` (búsqueda AMI y generador) | Push a `feat/nexoandes-u3` | Commit base para la etapa `dependencies` | Git |
| 2026-12-06 19:01–19:05 | Pipeline `dependencies` run 47688495015 (commit `57c74bd`): plan 26 create/0/0 revisado y aprobado por JoacoZun | Apply **falló**: 25 recursos creados (VPC, subredes, rutas, SG, TG, ALB 2m13s, listener, alarma, panel, Launch Template) y bucket de coordinación creado, pero el proveedor no pudo leerlo: `s3:GetBucketObjectLockConfiguration` con **deny explícito de SCP** de Learner Lab | Restricción real de la plataforma; no se elude con otra API. Adaptación: el bucket lo crea el pipeline por CLI tras la aprobación (sin leer Object Lock) y Terraform gestiona bloqueo público, propiedad, cifrado y política. Se retira del state la entrada fallida del bucket (`terraform state rm`, sin borrar el recurso) | `u3/local/diagnostics/run1/apply.log`; captura run #1 |
