# Changelog

Los cambios relevantes del proyecto, del más reciente al más antiguo. El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]: fase 0, base y bootstrap

### Agregado
- **Bootstrap** (`infra/bootstrap`), con 14 recursos en `us-east-1`:
  - el bucket de state `enlanube-noticias-tfstate` y su configuración: versionado, historial acotado sin tocar la versión vigente, borrado de versiones denegado, cifrado, bloqueo de acceso público y TLS obligatorio;
  - el proveedor OIDC de GitHub;
  - el permissions boundary `noticias-workload-boundary`;
  - los roles `noticias-gh-plan` y `noticias-gh-deploy`.
- **Root `infra/envs/prod`**, todavía sin recursos, para probar la cadena plan → aprobación → apply.
- **Workflow `infra.yml`.** El plan y el apply corren en jobs separados, con aprobación manual en el environment `production`. El apply usa exactamente el plan revisado.
- **Dependabot** para OpenTofu y GitHub Actions.
- **Documentación:**
  - el README con la arquitectura, la seguridad y los costos;
  - el diagrama editable en diagrams.net ([docs/diagrams/architecture.drawio](docs/diagrams/architecture.drawio));
  - tres ADRs en [docs/adr/](docs/adr/).
- **Documentación operativa privada** en `docs/private/`, ignorada por git: runbook del bootstrap, configuración de GitHub, seguridad del repo público, versiones y el brief original.
- **Licencia MIT.**

### Decisiones
- **OpenTofu** en lugar de Terraform, con la versión 1.13.11 fijada.
- **El state vigente nunca se pierde.** El ciclo de vida no toca la versión vigente y siempre conserva las 10 versiones anteriores más recientes. La política del bucket niega `s3:DeleteObjectVersion` a todos.
- **Todo el state es remoto** en S3, con el lockfile nativo y sin tabla DynamoDB. El nombre del bucket es fijo y aparece en los bloques `backend`. El bootstrap se aplica la primera vez con un backend local temporal y después migra su state al bucket.
- **El plan viaja cifrado** con la plan encryption nativa de OpenTofu. `TF_ENCRYPTION` se define en el `env` del workflow, sin un script aparte.
- **Las actions se referencian por tag semver exacto** (por ejemplo `actions/checkout@v7.0.1`), no por SHA.
- **El account ID no aparece en los logs públicos.** `configure-aws-credentials` lo enmascara (`mask-aws-account-id`) y el resumen del plan lo reemplaza por `<account-id>`.
- **La cuenta AWS es estándar.** Un *project* de la nueva experiencia de AWS no sirve, porque sus SCPs bloquean el proveedor OIDC y fijan la región.
- **Convención de tags:**
  - las keys van en minúsculas y con guion medio (`project`, `brand`, `env`, `stack`, `managed-by`, `repository`, `iac-path`);
  - cada recurso suma `component` y `visibility`.
- **La confianza OIDC usa el formato inmutable del claim `sub`** (`repo:enlanube-dev@367448141/noticias@1491434222:...`), el que GitHub emite por defecto para repos creados desde el 15 de julio de 2026. Ata los roles a los IDs del owner y del repo, no solo a sus nombres.
- **`master` es la rama por defecto** y todo cambio entra por PR (ruleset sin push directo). El rol `gh-plan` confía en `master` (variable `github_default_branch`).
- **Los ARNs de los roles van como secrets**: `AWS_PLAN_ROLE_ARN` en el repo y `AWS_DEPLOY_ROLE_ARN` en el environment `production`.
- **Shields en el README:** estado del workflow `infra`, OpenTofu, AWS, Bedrock y licencia. Se suman nuevos a medida que se agregan componentes.
- **El código va sin comentarios.** La documentación vive en `README.md` y `docs/`.
