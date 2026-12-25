# Changelog

Los cambios relevantes del proyecto, del más reciente al más antiguo. Desde la versión 1.0.0, [release-please](https://github.com/googleapis/release-please) genera cada entrada a partir de los commits. Las anteriores se escribieron a mano, siguiendo [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## 1.0.0 (2026-12-25)


### Agregado

* agrega versionado automático con release-please ([#19](https://github.com/enlanube-dev/noticias/issues/19)) ([fabe06c](https://github.com/enlanube-dev/noticias/commit/fabe06c9617051f3c3a8325ca7dbc4df5da908ca))

## [Previo a 1.0.0]: texto de la portada y `domutils`

### Cambiado
- **Portada:** "Actualización cada hora" pasa a "Actualización automática", porque GitHub omite corridas programadas y la publicación no ocurre cada hora.

### Seguridad
- **`css-select` forzado a 7.0.0**, que trae `domutils` 4.1.2, para cerrar 6 vulnerabilidades (2 altas y 4 moderadas) que llegan por `svgo`.

## [Previo a 1.0.0]: retiro de Amazon Bedrock

### Cambiado
- **Diagrama de arquitectura:** `noticias-summarize` llama a OpenRouter (Claude Haiku 5.5), fuera de AWS, con la API key guardada en SSM Parameter Store.

### Eliminado
- **Amazon Bedrock como proveedor alternativo.** AWS no aprobó la cuota de tokens de Claude Haiku 5.5, así que OpenRouter queda como único proveedor:
  - la variable `llm_provider` (`LLM_PROVIDER`), el cliente de Bedrock y el extra `anthropic[bedrock]`;
  - las opciones `--provider`, `--region` y `--profile` de `eval_summaries.py`;
  - los permisos de Bedrock en el rol de la Lambda, el permissions boundary y los roles de CI. Los dos últimos requieren un apply local de `infra/bootstrap`.

## [Previo a 1.0.0]: revisión manual de noticias retenidas

### Agregado
- **`scripts/review.py`**, para revisar desde la terminal lo que la verificación dejó en `NEEDS_REVIEW`:
  - `list` y `show`: la cola con los problemas de cada noticia, y el detalle con el resumen y el texto de la fuente;
  - `approve`: publica el resumen tal como está;
  - `requeue`: borra el resumen y deja la noticia `PENDING` para volver a resumirla, con `--now` para invocar el barrido en el momento;
  - `discard`: la saca de la cola sin publicarla.
- **Atributos de revisión** en DynamoDB: `review`, `reviewed_at`, `discarded_at` y `requeued_at`.

### Cambiado
- **`recheck`** ya no revalida las noticias descartadas.
- **Prompt `v4`:** el título siempre va en español, aunque empiece con el nombre de un servicio, con un ejemplo. Con `v2` y `v3`, la noticia "Amazon RDS for SQL Server and Oracle now support…" volvió sin traducir: el ejemplo "Amazon RDS for SQL Server" de la regla de nombres llevaba al modelo a copiar el título entero.
- **`eval_summaries.py --url`** incluye siempre las noticias pedidas, para evaluar un caso puntual junto con las más recientes.

### Corregido
- **Falsos positivos de la verificación más estricta** en los servicios listados, detectados en la evaluación del prompt `v4`:
  - un nombre dentro de un compuesto con guion ("Graviton5" en "Graviton5-based") ahora cuenta como término completo;
  - los apóstrofos tipográficos se normalizan ("What’s New" = "What's New").

### Evaluación
- **Prompt `v4`**, 15 noticias reales con `--url` para la de RDS: el título de RDS sale traducido ("Amazon RDS for SQL Server y Oracle ahora admiten copias de seguridad automatizadas entre regiones…"). Quedaron 13 de 15 publicables; las otras 2 eran los falsos positivos de arriba, ya corregidos y cubiertos por tests.

### Decisiones
- **Volver a resumir pasa por el barrido:** el stream solo escucha `INSERT`, así que `requeue` deja la noticia `PENDING` y la resume el mismo código del barrido, con la key de OpenRouter en SSM. El script nunca lee la key.
- **Una noticia publicada que se vuelve a resumir sale del sitio** hasta que el nuevo resumen pase la verificación, para no dejar publicado algo que ya se decidió corregir.
- **`approve` conserva los `fidelity_issues`**, para que quede registro de qué se aprobó a mano.

## [Previo a 1.0.0]: verificación de fidelidad más estricta

### Corregido
- **Cifras en palabras:** la salida en español ya no puede inventar cantidades escritas en palabras ("cinco regiones", "el doble", "10 mil"). Se convierten a número y se comparan con la fuente.
- **Decimales:** `1.5` ya no coincide con `15` ni con `5`. Cada número se compara por su valor, con coma o punto como separador decimal o de miles.
- **Regiones por nombre:** los nombres oficiales de región en la salida ("Europe (Frankfurt)") se verifican igual que los códigos. Los países, zonas y ciudades en español ("Japón", "Bombay") tienen que corresponder a la fuente.
- **Servicios sin prefijo:** los nombres con forma técnica (`DynamoDB`, `EC2`) y los productos de AWS conocidos (`Aurora`, `Lambda`) se verifican aunque no lleven "Amazon" o "AWS".
- **Sufijos inventados:** en "Amazon/AWS X", las palabras que siguen al nombre conocido también tienen que estar en la fuente.
- **Servicios listados:** se buscan como término completo y ya no como subcadena, así que "Amazon RD" no pasa por "Amazon RDS".

### Decisiones
- **Medición antes de desplegar:** los 53 resúmenes publicados, contra el texto actual de sus feeds, no tienen problemas nuevos. Al agregarles un dato inventado, el chequeo nuevo lo marca en la mayoría de los casos, y el anterior en ninguno salvo el sufijo inventado. Las excepciones son los casos en que la fuente sí traía ese dato.
- **Palabras con mayúscula en español sin revisar:** los nombres traducidos ("Territorios del Noroeste", "Entorno de Vista Previa") son fieles y se marcaban como inventados. Solo se revisan las palabras con forma técnica y los productos de AWS conocidos.
- **Sin `uno` ni `una`:** en español también son artículos, así que no se pueden revisar como cifras.

## [Previo a 1.0.0]: rediseño "Cloud Editorial"

### Agregado
- **Páginas por tema** (`/tema/<tema>/`, con paginación). El tema se calcula en el build a partir del título original y de los servicios.
- **Insignias** de proveedor, tema y estado (*Disponibilidad general* o *Preview*, solo cuando el título original lo dice).
- **Cabecera fija:**
  - navegación Portada, AWS y Explorar (menú con temas y proveedores);
  - buscador con atajo Ctrl/⌘ + K;
  - acceso a RSS;
  - selector de tema oscuro, claro o del sistema, que se guarda en `localStorage`.
- **Columna lateral** con los proveedores, los temas con su contador y la suscripción por RSS. En pantallas chicas se oculta y su contenido queda en el menú Explorar.
- **Filtros** por tema y por proveedor, con scroll horizontal en móvil.
- **Dependencia** `@lucide/astro` 1.91.0 para los íconos. Renderiza SVG en el build, sin JavaScript en el cliente.

### Cambiado
- **Diseño:** tokens del brief en custom properties, con tema oscuro por defecto.
- **Tipografías:** Geist, Inter y JetBrains Mono reemplazan a Schibsted Grotesk y Literata.
- **Portada:** hero compacto y línea de tiempo por día con tarjetas. Cada tarjeta muestra la fuente con enlace al original, la región, la hora y "Leer noticia".
- **Página de noticia:** la ficha (servicios, regiones, fuente, proveedor, tema y fecha) pasa a una columna lateral.
- **Favicon:** ahora es el logo de nube de la marca.

### Decisiones
- **Sin logos de proveedores:** cada proveedor aparece con un ícono de nube y su nombre, en el color del proveedor (naranja para AWS).
- **Un solo color de acento** (`--accent`) para los íconos e insignias de tema, *Preview* y los estados activos, para no saturar con un color por tema. Además del acento solo quedan el color de cada proveedor y el verde de *Disponibilidad general* y del indicador de actualización.
- **Sin datos de relleno:** no se muestran proveedores, contadores ni tiempos de lectura que el pipeline no produce.
- **Búsqueda en una página propia:** el atajo lleva a `/buscar/` en lugar de abrir el modal de Pagefind, que sumaría unos 180 KB de JavaScript a todas las páginas.
- **`--text-secondary` claro `#5E6E84`** en lugar de `#64748B`, para cumplir AA (4,75:1) sobre `--surface-hover`.

## [Previo a 1.0.0]: correcciones de la auditoría de seguridad

### Seguridad
- **Open redirect en la CloudFront Function:** una ruta como `//otro.dominio/x` respondía `Location: //otro.dominio/x/`, que el navegador sigue hacia otro dominio. Ahora toda redirección es absoluta al dominio canónico.
- **Tope de noticias nuevas por fuente** (`max_new_per_source`, 50 por defecto): un feed alterado ya no puede disparar miles de resúmenes pagados en una ejecución.
- **Fechas futuras:** se descartan las noticias con fecha más de 1 hora en el futuro, que quedaban fijas arriba del sitio.
- **Redirecciones de la descarga:** `fetch` solo sigue redirecciones hacia `https://`.
- **Host de los links:** el adapter descarta los links que no son del mismo host que el feed.
- **Etiquetas de cierre anidadas:** `render_source` las quita hasta que no queda ninguna (antes, `</fu</fuente>ente>` dejaba un `</fuente>`).
- **Slugs:** cuando el sufijo de desempate de una dirección también está ocupado, se prueba uno más largo.

## [Previo a 1.0.0]: fase 4, hosting, DNS y publicación

### Agregado
- **Módulo `infra/modules/site`:**
  - bucket S3 privado con OAC, bloqueo de acceso público y rechazo de pedidos sin TLS;
  - distribución de CloudFront con HTTP/3, IPv6, `TLSv1.2_2025` y página 404 propia;
  - CloudFront Function que resuelve `index.html`, agrega la barra final y redirige hosts no canónicos;
  - response headers policy con HSTS, CSP, `Permissions-Policy`, `Cross-Origin-Opener-Policy` y sin el header `Server` de S3;
  - rol `noticias-gh-publish` (OIDC, solo rama `master`, con el permissions boundary).
- **DNS en Cloudflare** desde `infra/envs/prod` (provider `cloudflare/cloudflare` 5.30.0):
  - certificado ACM validado por DNS;
  - CNAME `noticias` a CloudFront;
  - redirect 301 de `news.enlanube.dev` con una Redirect Rule.
- **Workflow `publish-site`:** cada hora a los :15, en merges que tocan el sitio y a mano. Publica solo si cambió `META#last_change`, sube a S3 con caché diferenciada, invalida CloudFront y limpia los assets viejos.
- **Output `table_arn`** del módulo `pipeline`, y outputs `site_url`, `site_bucket`, `site_distribution_id` y `publish_role_arn` en `prod`.
- **Shields** de `publish-site`, CloudFront y Cloudflare.

### Cambiado
- **Workflow `infra`:** recibe `CLOUDFLARE_API_TOKEN` para el plan y el apply.

### Decisiones
- **`PriceClass_All` en lugar de `PriceClass_100`:** los lectores están sobre todo en Latinoamérica, y la clase 100 deja fuera los edges de Sudamérica. El free tier de CloudFront cubre el tráfico esperado en cualquier clase.
- **CSP sin `'unsafe-inline'` en scripts:** Pagefind solo necesita `'wasm-unsafe-eval'` y `worker-src 'self'`. `'unsafe-inline'` queda solo en estilos, por el `<style>` que inyecta la API de fuentes de Astro.
- **HSTS sin `preload`** por ahora: `preload` compromete a todo `enlanube.dev` y es difícil de revertir.
- **`noticias` sin proxy de Cloudflare:** TLS y caché quedan en CloudFront, sin doble caché ni un segundo certificado.

## [Previo a 1.0.0]: fase 3, sitio estático

### Agregado
- **Sitio en `site/`** con Astro 7.5.1, Pagefind 1.6.0 y Node.js 26 LTS:
  - portada paginada y agrupada por día, una página por noticia, listado por proveedor, búsqueda, RSS en español, sitemap y 404;
  - colección de contenido con el loader `file()` y esquema validado;
  - fuentes autohospedadas (Schibsted Grotesk y Literata) con la API de fuentes de Astro;
  - modo claro y oscuro, contraste AA, foco visible y sin JavaScript fuera de la búsqueda.
- **`pipeline/scripts/export_news.py`** y el módulo `noticias.export`: exportan las noticias publicadas con direcciones estables y regiones con su nombre oficial.
- **`NewsRepository.list_published()`**: consulta el índice `by_date` de la más nueva a la más antigua.
- **Nombre visible de cada fuente** (`name` en `config/sources.yaml`).
- **Workflow `site`**: `npm ci`, `npm audit`, `astro check`, build con datos de ejemplo y verificación de las páginas generadas. Dependabot vigila `site/` (npm).
- **Shields** del workflow `site`, Astro y Node.js.
- **Verificación de título sin traducir:** si el título en español queda igual al original, la noticia va a revisión. La primera revisión visual del sitio encontró uno publicado así.

### Corregido
- **Regiones guardadas como nombre** en noticias resumidas antes de la normalización: el export también las convierte a códigos, así que no se muestran duplicadas.

### Decisiones
- **La dirección de una noticia sale de la URL de la fuente**, no del título en español: el título puede cambiar si se vuelve a resumir, la dirección no.
- **El sitio no publica el texto original del feed**, solo el resumen y el enlace.
- **Diseño a partir de la fecha** (riel de almanaque), en lugar de tarjetas, para un contenido que es una secuencia diaria.
- **`css-what` forzado a 8.1.0** para cerrar 4 vulnerabilidades moderadas que llegan por `svgo`, que aún no publica una versión compatible.

## [Previo a 1.0.0]: ajustes tras la primera ejecución en producción

### Agregado
- **Revalidación** en `noticias-summarize` (`{"action": "recheck"}`): vuelve a pasar la verificación de fidelidad sobre las noticias en `NEEDS_REVIEW` con resumen guardado, sin llamar al modelo ni leer la API key.
- **Prompt `v3`:** `servicios` solo lleva productos del proveedor cloud copiados letra por letra (sin hardware de terceros, planes, APIs ni nombres armados); `regiones` lleva los códigos de las regiones que la fuente nombra por código o por nombre; los nombres de región van en inglés.

### Corregido
- **Falsos positivos de regiones.** La primera ingesta en producción dejó 46 noticias publicadas y 10 en revisión. En 7 de ellas el modelo había convertido bien los nombres de región de la fuente ("Asia Pacific (Tokyo)", "US East (N. Virginia, Ohio)") a códigos, pero la verificación solo buscaba el código literal. Ahora acepta el nombre oficial que publica `botocore`, también agrupado por zona. Las otras 3 eran nombres armados por el modelo y siguen en revisión.
- **`regiones` siempre como códigos.** Con el prompt `v3` el modelo a veces devuelve nombres ("South America (São Paulo)") en lugar de códigos. El módulo `regions.py` los convierte de forma determinista, incluidos los nombres agrupados y sin importar los acentos, y descarta lo que no es una región concreta. Evaluación con `v3`: 15 de 15 publicables y nombres de región en inglés.

## [Previo a 1.0.0]: fase 2, infraestructura del pipeline

### Agregado
- **Módulo `infra/modules/pipeline`**, usado por `infra/envs/prod` (24 recursos):
  - tabla DynamoDB `noticias` on-demand, con stream (`NEW_IMAGE`), índice `by_date`, PITR y protección contra borrado;
  - Lambdas `noticias-ingest` y `noticias-summarize` (Python 3.15, arm64, logs JSON con retención de 14 días);
  - roles bajo `/noticias/` con el permissions boundary y permisos mínimos por función;
  - EventBridge Scheduler: ingesta cada hora y barrido diario de pendientes;
  - stream → resumen con filtro `INSERT` de noticias, lotes de 5, bisect, 3 reintentos y DLQ en SQS;
  - alarmas (DLQ, atraso del stream, errores de ambas Lambdas) a un tópico SNS con suscripción por email;
  - AWS Budgets de USD 5 al mes, con alertas al 60% y 100% del gasto real y al 100% del pronóstico.
- **Barrido de pendientes** en `noticias-summarize` (`{"action": "sweep"}`), con tests.
- **`pipeline/scripts/build_lambda.py`**: zip reproducible para Lambda (dependencias para Linux arm64 y Python 3.15, con hashes del lock). Pesa unos 25 MiB.
- **Workflow `deploy-pipeline.yml`**: tests, build y publicación del código en ambas Lambdas, con aprobación en el environment `production`.
- **TFLint** 0.66.0 con el ruleset de AWS en el workflow `infra`. El CI también arma el zip de las Lambdas.
- **Shield** del workflow `deploy-pipeline`.

### Decisiones
- **El código de las Lambdas se despliega aparte de la infraestructura.** OpenTofu crea las funciones con un zip inicial vacío e ignora los cambios de código; el workflow `deploy-pipeline` publica el código real. Así los planes de infra no dependen del build.
- **Interruptor `summarize_enabled`**, encendido después de la evaluación (15 de 15 publicables con el prompt `v2`). Si se apaga, la ingesta sigue guardando noticias en `PENDING` y el barrido las procesa al volver a encenderlo.
- **Claude Haiku 5.5 vía OpenRouter** (`llm_provider = "openrouter"`). AWS rechazó la cuota de tokens de Bedrock para la cuenta nueva. OpenRouter expone la Messages API de Anthropic, así que se sigue usando el SDK oficial `anthropic` con el mismo modelo y precio. Bedrock queda como alternativa (`llm_provider = "bedrock"`) sin tocar el pipeline.
- **La API key de OpenRouter va en SSM Parameter Store** (`SecureString`, gratis), no en Secrets Manager (USD 0,40 al mes): no hay rotación automática que aprovechar. Se crea a mano, fuera de OpenTofu, y solo la Lambda de resumen la lee. El permissions boundary del bootstrap suma `ssm:GetParameter` sobre `/noticias/*` y `kms:Decrypt` vía SSM.
- **El email de alertas es un secret** (`ALERT_EMAIL`) y una variable `sensitive`: no aparece en el plan ni en los logs.
- **Las invocaciones asíncronas no se reintentan** (la ingesta vuelve a correr en una hora) y el Scheduler reintenta 2 veces si no logra invocar la ingesta.
- **Primera evaluación con noticias reales** (15 noticias, OpenRouter): 11 publicables y 4 a revisión, todas por falsos positivos. El modelo antepone "Amazon" o "AWS" a nombres que la fuente escribe sin prefijo ("Aurora MySQL", "IAM"). La verificación ahora acepta ese prefijo si el resto del nombre aparece en la fuente como palabra completa.
- **Prompt `v2`:** copia los nombres oficiales completos, sin traducir el "for" ("Amazon RDS for SQL Server", no "para") y sin agregar prefijos. `v1` queda en el repo para trazabilidad.
- **Sin concurrencia reservada:** las cuentas nuevas no tienen margen para reservarla; el stream ya limita la concurrencia a una invocación por shard.

## [Previo a 1.0.0]: fase 1, pipeline local

### Agregado
- **Paquete `noticias`** en `pipeline/` (Python 3.15, uv 0.13.15):
  - modelos normalizados (`Item`, `Summary`) e `id` = sha256 de la URL canónica, sin parámetros de tracking;
  - fuentes en `config/sources.yaml` con validación (ids en kebab-case, adapter conocido, solo https, sin duplicados);
  - descarga de feeds con `ETag`/`If-Modified-Since`, timeout y límite de 5 MiB;
  - adapters `rss` (genérico, usado por el AWS News Blog) y `aws_whats_new`;
  - repositorio DynamoDB: alta condicional (deduplicación), estado de cada feed, resultado del resumen condicionado a `PENDING` y marca `META#last_change`;
  - cliente de Claude (`ClaudeSummarizer`) con Claude Haiku 5.5, `effort: low` y salida con esquema JSON estricto, sobre OpenRouter o Amazon Bedrock;
  - prompt `v1` en español, que trata la fuente como dato y prohíbe completar información;
  - verificación de fidelidad determinista: regiones, cifras y servicios de la salida deben estar en la fuente;
  - handlers `ingest` (programado) y `summarize` (DynamoDB Streams, con `batchItemFailures`).
- **Tests** (61) con fixtures reales recortadas de ambos feeds y DynamoDB simulado con moto.
- **`scripts/eval_summaries.py`**: resume noticias reales y genera un reporte lado a lado en `reports/`.
- **Workflow `ci.yml`**: `uv sync --locked`, ruff (lint y formato), pytest y `uv audit`.
- **Dependabot** para las dependencias de Python (`uv`, en `/pipeline`).
- **Shields** de `ci`, Python y uv en el README.

### Decisiones
- **El AWS News Blog usa el adapter genérico `rss`**: su feed trae el artículo completo en `content:encoded` y no necesita un adapter propio.
- **El índice `by_date` solo contiene noticias publicadas**: el atributo `feed` se escribe recién al pasar a `PUBLISHED`.
- **Rechazos y respuestas inválidas del modelo van a `NEEDS_REVIEW`**, no a reintentos: repetir la llamada no los corrige. Los errores de infraestructura sí se reintentan y, al agotarse, van a la DLQ.
- **Ante un error en un lote del stream se corta el procesamiento** y se reporta solo ese registro; Lambda reintenta desde ahí. Antes de resumir se relee el ítem para no pagar dos veces el mismo resumen.
- **Solo se ingestan noticias de los últimos 7 días**, configurable con `MAX_AGE_DAYS`.
- **Dependencias auditadas** con `uv audit` (sin vulnerabilidades conocidas al cerrar la fase).

## [Previo a 1.0.0]: fase 0, base y bootstrap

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
