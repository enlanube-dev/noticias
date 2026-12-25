# Threat model: noticias.enlanube.dev
<!-- threat-model-format: 1 -->

## System
Sitio estático de noticias cloud en español. Un pipeline serverless en AWS (EventBridge Scheduler, dos Lambdas en
Python, DynamoDB) lee feeds RSS oficiales, resume cada noticia con Claude Haiku 5.5 vía OpenRouter y verifica la
salida contra la fuente. GitHub Actions construye el sitio con Astro y Pagefind y lo publica en S3 privado detrás de
CloudFront. El DNS está en Cloudflare. Lo opera una sola persona, en una cuenta AWS dedicada. No hay usuarios,
login, formularios ni API pública: el lector solo hace GET de archivos estáticos. No se despliegan
`pipeline/tests/`, `pipeline/scripts/eval_summaries.py`, `site/fixtures/` ni `docs/`.

## Principals
- P1 Lector anónimo: cualquiera en internet. Controls: la URL, el query string, los headers y el host de cada pedido
  a CloudFront. Trusted for: nothing.
- P2 Contenido de los feeds: el texto, los títulos, los links y las categorías de cada ítem RSS que se ingiere. Lo
  publica AWS, pero se trata como no confiable (un feed comprometido, un intermediario o texto que contiene
  instrucciones para el modelo). Controls: todo el XML del feed, dentro de 5 MB. Trusted for: nothing.
- P3 Modelo LLM (OpenRouter y el proveedor que enruta): devuelve el JSON del resumen. Controls: título, resumen,
  puntos clave, servicios y regiones. Trusted for: nothing; su salida pasa por la verificación de fidelidad.
- P4 Autor de un pull request: cualquiera con cuenta de GitHub, porque el repo es público. Controls: el código del PR.
  Trusted for: nothing. Los PRs de forks no reciben secrets (assumed: configuración por defecto de GitHub).
- P5 Dependencias y actions de terceros: paquetes de PyPI y npm fijados en lockfiles, providers de OpenTofu y
  GitHub Actions fijadas por tag. Trusted for: lo que hacen en el build y en CI.
- P6 Mantenedor: la única persona con escritura en `master`, aprobador del environment `production`, dueño de la
  cuenta AWS y de la zona de Cloudflare. Trusted for: todo.

## Assets
- A1 Integridad del sitio publicado: un atacante que escribe en el bucket o en el DNS sirve contenido arbitrario
  bajo `noticias.enlanube.dev` (y con HSTS `includeSubDomains`, afecta a `enlanube.dev`).
- A2 Fidelidad editorial: una noticia publicada con datos que no están en la fuente (regiones, cifras, servicios).
- A3 Credenciales: la API key de OpenRouter (SSM `/noticias/openrouter-api-key`), el token de Cloudflare (secret
  `CLOUDFLARE_API_TOKEN`), la passphrase del plan cifrado y las sesiones OIDC de los roles de GitHub.
- A4 Cuenta AWS y state de OpenTofu: los roles `gh-deploy` y `gh-plan`, el permissions boundary y el bucket de state.
- A5 Gasto: tokens de OpenRouter e invocaciones de Lambda; un bucle de reintentos o una inundación de ítems gasta
  plata real.
- A6 Lectores: ejecución de script en `noticias.enlanube.dev` o un link de la fuente que lleva a otro sitio.

## Wanted
- W1 Texto controlado por un feed o por el modelo que llega como HTML o script ejecutable al sitio, o un link de la
  fuente con un esquema distinto de `https:`. Where: S2, S4, S5. Why: es la única entrada no confiable que termina
  en el navegador del lector (assumed).
- W2 Una noticia publicada que no pasa por `fidelity.check`, o un camino que publica algo que la verificación
  rechazaría. Where: S3. Why: "no se inventa nada" es la regla editorial central.
- W3 Un PR, un fork o un evento de GitHub que obtiene credenciales de AWS, el token de Cloudflare o escribe en el
  bucket, el DNS o la infraestructura. Where: S6, S7. Why: el repo es público y CI tiene permisos de escritura.
- W4 Un rol de CI o de Lambda que puede escalar privilegios: crear o modificar roles sin el boundary, modificar el
  boundary, leer la key de OpenRouter o escribir el state fuera de su alcance. Where: S7. Why: protege A3 y A4
  (assumed).
- W5 Un pedido de P1 que hace que CloudFront sirva contenido de otro origen, lea objetos internos del bucket
  (`.publish/`) o redirija a un host externo. Where: S5.
- W6 Entrada de un feed que dispara gasto sin límite en el modelo o en Lambda (reintentos infinitos, ítems
  duplicados que se resumen varias veces). Where: S1, S3.

## Not wanted
(Sin entradas todavía: las agregan los dueños.)

## Validation
- V1 Un hallazgo nombra el principal (P1 a P5), la entrada exacta que controla y el camino en el código hasta el
  efecto, con archivo y símbolo de cada paso.
- V2 Para W1, mostrar el valor que entra (un campo del feed o del JSON del modelo) y el lugar donde se renderiza sin
  escapar o como atributo peligroso. Astro escapa las expresiones `{...}` por defecto.
- V3 Para W3 y W4, citar el trigger del workflow o la condición del trust de IAM que lo permite; el `sub` de OIDC
  usa el formato inmutable con IDs de owner y repo.
- V4 Los tests corren con `cd pipeline && uv run pytest`; no llaman a AWS ni al modelo.

## Surfaces
### S1 Ingesta de feeds
- paths: `pipeline/src/noticias/sources/**`, `pipeline/src/noticias/text.py`, `pipeline/src/noticias/models.py`, `pipeline/src/noticias/handlers/ingest.py`, `pipeline/src/noticias/config.py`, `config/sources.yaml`
- reached by: P2
- input: bytes del feed (XML RSS/Atom), headers `ETag` y `Last-Modified`.
- invariants:
  - I1 Solo se piden URLs `https://`, las redirecciones solo se siguen hacia `https://` y la respuesta se corta en 5 MB. Enforced: `pipeline/src/noticias/sources/http.py` `fetch`, `HttpsOnlyRedirectHandler`.
  - I2 Un ítem sin link `https://` del mismo host que el feed, sin título, sin texto o sin fecha se descarta. Enforced: `pipeline/src/noticias/sources/rss.py` `RssAdapter.to_item`, `RssAdapter.same_host`.
  - I3 El texto fuente es texto plano (sin HTML) y se trunca a 12.000 caracteres. Enforced: `pipeline/src/noticias/text.py` `html_to_text`, `truncate`.
  - I4 Un ítem se escribe una sola vez: `PutItem` condicional sobre `sha256(url canónica)`. Enforced: `pipeline/src/noticias/repo.py` `NewsRepository.put_new`, `pipeline/src/noticias/models.py` `canonical_url`.
  - I23 Cada ejecución guarda como máximo `max_new_per_source` noticias nuevas por fuente y descarta las fechadas más de 1 hora en el futuro. Enforced: `pipeline/src/noticias/handlers/ingest.py` `ingest_source`.
- sinks: DynamoDB `PutItem`, el stream que dispara el resumen.

### S2 Resumen con el modelo
- paths: `pipeline/src/noticias/summarize/**`, `pipeline/src/noticias/handlers/summarize.py`, `pipeline/src/noticias/regions.py`
- reached by: P2, P3
- input: título y texto del feed dentro del prompt; JSON de respuesta del modelo.
- invariants:
  - I5 El texto del feed va delimitado y sin las etiquetas de cierre del delimitador, también anidadas. Enforced: `pipeline/src/noticias/summarize/llm.py` `render_source`, `strip_closing_tags`.
  - I6 La respuesta tiene que ser un objeto JSON con campos de texto no vacíos; si no, la noticia va a `NEEDS_REVIEW`. Enforced: `pipeline/src/noticias/summarize/llm.py` `parse_summary`.
  - I7 Antes de llamar al modelo se relee el ítem y solo sigue si está `PENDING`. Enforced: `pipeline/src/noticias/handlers/summarize.py` `process`.
  - I8 La key de OpenRouter se lee de SSM en runtime y no se registra. Enforced: `pipeline/src/noticias/handlers/summarize.py` `read_parameter`.
- sinks: la API de OpenRouter (gasto), `UpdateItem` del estado.

### S3 Verificación y publicación de estado
- paths: `pipeline/src/noticias/summarize/fidelity.py`, `pipeline/src/noticias/repo.py`
- reached by: P3
- input: el resumen ya parseado.
- invariants:
  - I9 Solo se pasa a `PUBLISHED` si `fidelity.check` no devuelve problemas; regiones (por código, por nombre oficial o por lugar en español), números (también en palabras en español, comparados por valor) y servicios (con o sin prefijo Amazon/AWS, completos) tienen que estar en la fuente. La única excepción es la aprobación manual de un operador con `pipeline/scripts/review.py`, que deja `review = approved`. Enforced: `pipeline/src/noticias/summarize/fidelity.py` `check`, `pipeline/src/noticias/handlers/summarize.py` `process`, `recheck`.
  - I10 El cambio de estado es condicional al estado esperado. Enforced: `pipeline/src/noticias/repo.py` `NewsRepository._update_status`.
- sinks: el índice `by_date` (lo que se publica) y `META#last_change`.

### S4 Export y build del sitio
- paths: `pipeline/src/noticias/export.py`, `pipeline/scripts/export_news.py`, `site/src/**`, `site/astro.config.mjs`, `site/package.json`
- reached by: P2, P3, P5
- input: noticias `PUBLISHED` (texto del feed y del modelo).
- invariants:
  - I11 La dirección de cada noticia se arma con `[a-z0-9-]` a partir de la URL de la fuente y es única. Enforced: `pipeline/src/noticias/export.py` `source_slug`, `_path`.
  - I12 Los datos pasan por un esquema que exige una URL válida. Enforced: `site/src/content.config.ts` `z.url`.
  - I13 Ningún campo se renderiza como HTML crudo (`set:html` no se usa). Enforced: `site/src/pages/noticias/[...id].astro`.
- sinks: HTML estático, RSS y el índice de Pagefind.

### S5 Entrega (CloudFront y S3)
- paths: `infra/modules/site/**`
- reached by: P1
- input: método, host, URI y query string del pedido.
- invariants:
  - I14 El bucket solo se lee desde esta distribución (OAC + `AWS:SourceArn`) y rechaza pedidos sin TLS. Enforced: `infra/modules/site/bucket.tf` `aws_s3_bucket_policy.site`.
  - I15 Un host distinto del canónico recibe 301 al dominio canónico; toda redirección es absoluta al dominio canónico. Enforced: `infra/modules/site/functions/viewer-request.js` `handler`.
  - I16 Toda respuesta lleva CSP, HSTS, `nosniff` y `X-Frame-Options: DENY`. Enforced: `infra/modules/site/cloudfront.tf` `aws_cloudfront_response_headers_policy.site`.
- sinks: objetos del bucket servidos al lector.

### S6 CI/CD de GitHub
- paths: `.github/workflows/**`, `.github/dependabot.yml`
- reached by: P4, P5, P6
- input: eventos `pull_request`, `push` a `master`, `schedule` y `workflow_dispatch`; el código del PR.
- invariants:
  - I17 Ningún workflow usa `pull_request_target`; los permisos por defecto son `contents: read` y el checkout no persiste credenciales. Enforced: `.github/workflows/*.yml` `permissions`, `persist-credentials: false`.
  - I18 El apply y el deploy de Lambdas solo corren desde `master` con aprobación en el environment `production`. Enforced: `.github/workflows/infra.yml` `apply`, `.github/workflows/deploy-pipeline.yml` `deploy`.
  - I19 El plan viaja cifrado y el account ID se enmascara. Enforced: `.github/workflows/infra.yml` `TF_ENCRYPTION`, `mask-aws-account-id`.
  - I24 Solo `release-please` puede escribir en el repo desde CI: corre en `master`, no hace checkout ni ejecuta código del repo, y no usa credenciales de AWS. Enforced: `.github/workflows/release-please.yml` `permissions`, `on`.
- sinks: `tofu apply`, `UpdateFunctionCode`, `s3 sync` al bucket del sitio, commits, tags y releases del repo.

### S7 IAM, OIDC y DNS
- paths: `infra/bootstrap/**`, `infra/modules/pipeline/iam.tf`, `infra/modules/site/publish.tf`, `infra/envs/prod/**`
- reached by: P4, P6
- input: el token OIDC de GitHub (claims `sub` y `aud`).
- invariants:
  - I20 Cada rol de GitHub confía en un `sub` exacto: `gh-plan` en PRs, `gh-deploy` en el environment `production`, `gh-publish` en `refs/heads/master`. Enforced: `infra/bootstrap/roles.tf`, `infra/modules/site/publish.tf` `data.aws_iam_policy_document.publish_trust`.
  - I21 CI solo crea roles bajo `/noticias/` con el permissions boundary y no puede modificar ni quitar el boundary. Enforced: `infra/bootstrap/roles.tf` `IamRolesWithBoundary`, `infra/bootstrap/boundary.tf`.
  - I22 Solo la Lambda de resumen lee el parámetro de la key. Enforced: `infra/modules/pipeline/iam.tf`.
- sinks: recursos de AWS, registros y reglas de Cloudflare.

## Global invariants
- G1 No hay access keys de AWS: todo acceso desde GitHub es por OIDC con sesiones de 1 hora. Enforced: `infra/bootstrap/oidc.tf`, `infra/bootstrap/roles.tf`.
- G2 Ningún secret vive en el repo, el state ni los logs: la key de OpenRouter está en SSM y se crea a mano; el token de Cloudflare es un secret de GitHub. Enforced: `pipeline/src/noticias/handlers/summarize.py` `read_parameter`, `.github/workflows/infra.yml` `env`.
