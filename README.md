# noticias · enlanube

[![infra](https://github.com/enlanube-dev/noticias/actions/workflows/infra.yml/badge.svg?branch=master)](https://github.com/enlanube-dev/noticias/actions/workflows/infra.yml)
[![OpenTofu](https://img.shields.io/badge/OpenTofu-1.13.11-FFDA18?logo=opentofu&logoColor=black)](https://opentofu.org)
[![AWS](https://img.shields.io/badge/AWS-serverless-FF9900)](https://aws.amazon.com)
[![Amazon Bedrock](https://img.shields.io/badge/Amazon%20Bedrock-Claude%20Haiku%205.5-01A88D)](https://aws.amazon.com/bedrock/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**Noticias cloud en español: traducciones y resúmenes automáticos de anuncios oficiales, siempre con link a la fuente. 100% serverless.**

🌐 [noticias.enlanube.dev](https://noticias.enlanube.dev) · primer producto de la marca [enlanube](https://enlanube.dev)

> 🚧 En construcción: fase 0 (base e infraestructura de bootstrap).

## Qué hace
1. Lee cada hora las fuentes oficiales. Para empezar: AWS *What's New* y AWS News Blog.
2. Por cada noticia nueva, genera con un LLM (Claude Haiku en Amazon Bedrock) el título traducido y un resumen en español.
3. Publica un sitio estático donde cada noticia tiene su link a la fuente original.

## Reglas editoriales
- **No se inventa nada.** El resumen usa solo el texto de la fuente. Una verificación automática compara regiones, cifras y servicios con el original. Si algo no cuadra, la noticia no se publica y queda en revisión.
- **Toda noticia enlaza a su fuente.**
- **Los nombres de servicios, regiones y términos técnicos no se traducen.**

## Arquitectura


![](docs/diagrams/architecture.png)


### Flujo
**Ingesta y resumen** (cada hora):

```mermaid
sequenceDiagram
    autonumber
    participant SCH as EventBridge Scheduler
    participant ING as Lambda<br/>noticias-ingest
    participant RSS as Feeds RSS de AWS
    participant DDB as DynamoDB<br/>noticias
    participant SUM as Lambda<br/>noticias-summarize
    participant BR as Bedrock<br/>Claude Haiku 5.5
    participant DLQ as SQS DLQ
    participant ALR as CloudWatch + SNS

    SCH->>ING: invoca cada hora
    ING->>RSS: GET feed con ETag / If-Modified-Since
    alt el feed no cambió
        RSS-->>ING: 304 Not Modified
    else hay novedades
        RSS-->>ING: 200 con los ítems
        loop por cada ítem
            ING->>DDB: PutItem condicional, status PENDING
            alt la noticia ya existe
                DDB-->>ING: ConditionalCheckFailed, se ignora
            else noticia nueva
                DDB-->>ING: OK
                DDB--)SUM: evento del stream (INSERT)
            end
        end
    end
    SUM->>BR: InvokeModel con prompt v1 y texto fuente
    BR-->>SUM: JSON con título, resumen, puntos clave, servicios y regiones
    SUM->>SUM: verificación de fidelidad contra el texto fuente
    alt todo está en la fuente
        SUM->>DDB: status PUBLISHED y marca META#35;last_change
    else algún dato no está en la fuente
        SUM->>DDB: status NEEDS_REVIEW con fidelity_issues
    end
    opt falla después de los reintentos
        SUM--)DLQ: registro fallido
        DLQ--)ALR: alarma
        ALR--)ALR: email al autor
    end
```

**Publicación del sitio y lectura:**

```mermaid
sequenceDiagram
    autonumber
    participant GH as GitHub Actions<br/>publish-site
    participant STS as AWS STS
    participant DDB as DynamoDB<br/>noticias
    participant S3 as S3<br/>sitio privado
    participant CF as CloudFront
    participant DNS as Cloudflare DNS
    actor L as Lector

    GH->>STS: AssumeRoleWithWebIdentity con token OIDC
    STS-->>GH: credenciales temporales de 1 hora
    GH->>DDB: GetItem META#35;last_change
    alt sin cambios desde el último build
        GH->>GH: termina sin publicar
    else hay noticias nuevas
        GH->>DDB: Query del índice by_date, solo PUBLISHED
        GH->>GH: export JSON, astro build y Pagefind
        GH->>S3: s3 sync
        GH->>CF: invalidación /*
    end
    L->>DNS: noticias.enlanube.dev
    DNS-->>L: CNAME a CloudFront
    Note over L,DNS: news.enlanube.dev responde 301 a noticias.enlanube.dev
    L->>CF: GET de una página
    opt la página no está en caché
        CF->>S3: GetObject vía OAC
        S3-->>CF: HTML
    end
    CF-->>L: HTML con headers de seguridad (CSP, HSTS)
```

**Despliegue de infraestructura** (todo cambio entra por PR; plan, aprobación manual y apply):

```mermaid
sequenceDiagram
    autonumber
    actor DEV as Autor
    participant GH as GitHub Actions<br/>infra.yml
    participant STS as AWS STS
    participant S3 as S3<br/>state de OpenTofu
    participant AWS as Recursos de AWS

    DEV->>GH: PR con cambios en infra/
    Note over DEV,GH: en el PR corre el mismo plan, sin apply
    DEV->>GH: merge del PR a master
    GH->>STS: AssumeRoleWithWebIdentity como gh-plan
    STS-->>GH: credenciales de solo lectura
    GH->>S3: lock y lectura del state
    GH->>AWS: lectura del estado real
    GH->>GH: tofu plan, cifrado con la passphrase
    alt sin cambios
        GH-->>DEV: termina, no hay nada que aplicar
    else hay cambios
        GH-->>DEV: plan en el resumen del job, espera aprobación
        DEV->>GH: aprueba en el environment production
        GH->>STS: AssumeRoleWithWebIdentity como gh-deploy
        STS-->>GH: credenciales acotadas por el boundary
        GH->>AWS: tofu apply del plan aprobado
        GH->>S3: guarda el state nuevo y libera el lock
    end
```

### Ingesta (`noticias-ingest`)
- Lee `config/sources.yaml`. Cada fuente declara `provider` (aws, azure, gcp…), `adapter` y `url`.
- Cada adapter convierte su feed en un `Item` normalizado. El adapter `rss` es genérico; los específicos solo corrigen particularidades de cada fuente.
- Deduplica con un `PutItem` condicional sobre `id = sha256(url canónica)`. Si el ítem ya existe, no se escribe nada y tampoco se dispara el stream.
- Usa `ETag` y `If-Modified-Since` para no descargar feeds que no cambiaron.

### Resumen (`noticias-summarize`)
- Se dispara con DynamoDB Streams, filtrando solo `INSERT`. Que Lambda lea el stream no tiene costo.
- Llama a Bedrock a través de una interfaz `Summarizer`. El modelo es configurable y cambiarlo no toca el pipeline.
- La salida es JSON estructurado: `{titulo, resumen, puntos_clave[], servicios[], regiones[]}`.
- Si falla, reintenta con bisect y, al agotar los reintentos, manda el registro a la DLQ de SQS, que dispara una alarma.

### Datos (DynamoDB `noticias`, on-demand)
| Atributo | Descripción |
|---|---|
| `id` (PK) | sha256 de la URL canónica |
| `provider`, `source` | p. ej. `aws`, `aws-whats-new` |
| `url`, `published_at`, `title_en`, `source_text` | datos originales (`source_text` se guarda para auditoría) |
| `title_es`, `summary_es`, `key_points` | salida del LLM |
| `status` | `PENDING` · `PUBLISHED` · `NEEDS_REVIEW` · `FAILED` |
| `model_id`, `prompt_version`, `fidelity_issues` | trazabilidad |

- GSI `by_date`: (`feed` = "ALL", `published_at`), para listar en orden cronológico.
- Ítem `META#last_change`: indica que hay algo nuevo para publicar.

### Sitio
- Astro genera HTML estático a partir de un JSON exportado de DynamoDB en tiempo de build.
- Páginas: home paginada, una página por noticia, listado por proveedor y `/rss.xml` en español. La búsqueda usa Pagefind (estática).
- Se publica en S3 privado detrás de CloudFront con OAC.

### Fidelidad: "no inventar"
1. **Prompt versionado** (`prompts/v1.md`): pide usar solo el texto de la fuente, omitir lo que no esté (sin completar), y dejar sin traducir los nombres de servicios, regiones y términos técnicos.
2. **Salida estructurada** con un esquema JSON.
3. **Verificación determinista** (`fidelity.py`): todo código de región, número o porcentaje y nombre de servicio "Amazon/AWS X" que aparezca en la salida tiene que estar en `source_text`. Si alguno no está, la noticia queda en `NEEDS_REVIEW` y no se publica.
4. **Trazabilidad**: cada noticia registra `model_id` y `prompt_version`.

### Extensibilidad
Para agregar una fuente nueva, como Azure Updates o GCP Release Notes, se agrega una entrada en `config/sources.yaml`. Solo hace falta un adapter nuevo si el feed tiene particularidades. El resto del pipeline y el sitio no cambian.

## Seguridad
- **GitHub → AWS** por OIDC, sin access keys. Hay tres roles con alcance mínimo: plan (PRs), deploy (environment `production`, con aprobación manual) y publish.
- **Permissions boundary** en todos los roles del producto. CI no puede crear roles sin el boundary ni modificarlo.
- **State de OpenTofu** en un bucket S3 privado, versionado y cifrado, con lock nativo. La versión vigente nunca expira y nadie puede borrar versiones.
- **Repo público sin secretos:** nada de state, tfvars ni credenciales en git; el plan viaja cifrado y el account ID se oculta en los logs de Actions.
- **Bucket del sitio** privado, accesible solo vía OAC. Headers de seguridad (CSP y HSTS) desde CloudFront.
- **Prompt injection** desde los feeds: el texto RSS se trata como dato, el modelo no tiene herramientas y la verificación de fidelidad filtra la salida.
- **Excepción a "sin llaves"**: el provider de Cloudflare usa un API token acotado a la zona `enlanube.dev` (DNS y reglas), guardado como secret de GitHub.

## Costo
Meta: **menos de USD 5 al mes**. Estimación: **USD 0,25 a 1 al mes**, casi todo en Bedrock.

Supuestos: entre 350 y 450 noticias al mes (unas 3 veces más durante re:Invent), cada una con unos 2.000 tokens de entrada y 500 de salida. La ingesta corre cada hora y el sitio se reconstruye solo cuando hay cambios.

| Recurso | Uso | USD/mes |
|---|---|---|
| Bedrock, Claude Haiku 5.5 (referencia: USD 0,10 entrada / 0,50 salida por millón de tokens) | ~0,8M tokens de entrada, ~0,2M de salida | ~0,20 (pico ~0,60) |
| Lambda | ~1.200 invocaciones, 256 MB, arm64 | 0 (free tier) |
| EventBridge Scheduler | ~730 invocaciones | 0 (14M gratis) |
| DynamoDB on-demand + Streams | < 100 MB, pocos miles de escrituras | ~0 |
| S3 (sitio, state) | < 1 GB | ~0,03 |
| CloudFront, CloudFront Functions, ACM | dentro del free tier | 0 |
| CloudWatch Logs (retención de 14 días) y alarmas, SQS, SNS | dentro del free tier | 0 |
| GitHub Actions | repo público | 0 |
| **Total** | | **~0,25 a 1** |

El dominio `enlanube.dev` se paga aparte, alrededor de USD 12 al año en Cloudflare.

**Qué se evita a propósito:**

| Recurso | Costo evitado |
|---|---|
| NAT Gateway | ~USD 32/mes. Las Lambdas no van en VPC |
| Hosted zone de Route 53 | USD 0,50/mes. El DNS está en Cloudflare |
| Secrets Manager | USD 0,40 por secreto. Se usa OIDC; si hace falta un parámetro, SSM Parameter Store estándar |
| KMS CMK | USD 1/mes. Se usan las llaves administradas por AWS (SSE-S3, la de DynamoDB) |
| Tabla DynamoDB para locks de OpenTofu | El lockfile nativo de S3 (`use_lockfile`) la reemplaza |
| Builds en CodeBuild | Se usa GitHub Actions, gratis en un repo público |

**Protección:** AWS Budgets con alertas a USD 3 y USD 5 por email, y alarmas de la DLQ y de errores de Lambda para detectar bucles de reintentos que dispararían el gasto en Bedrock.

## Decisiones de diseño
Las decisiones principales y sus alternativas están en [docs/adr/](docs/adr/): OpenTofu como IaC, hosting en S3 + CloudFront y el modelo LLM con verificación de fidelidad.

## Stack
OpenTofu · Python (Lambda) · Amazon DynamoDB · Amazon Bedrock · Astro + Pagefind · S3 + CloudFront · GitHub Actions con OIDC, sin access keys · Cloudflare DNS.

Siempre se usan las últimas versiones estables, fijadas en los lockfiles y en los workflows.

## Estructura
```
config/      fuentes (sources.yaml)
pipeline/    código Python de las Lambdas (ingesta, resumen, fidelidad)
site/        sitio estático (Astro)
scripts/     export de datos, build de Lambdas, evaluación de resúmenes
infra/       OpenTofu: bootstrap/, modules/, envs/prod/
docs/        diagrama de arquitectura (diagrams.net) y ADRs
assets/      imágenes del README (capturas, diagrama exportado)
```

## Puesta en marcha
1. **Cuenta AWS estándar** (no un *project* de la nueva experiencia de AWS) y bootstrap de `infra/bootstrap`, aplicado localmente una sola vez: crea el bucket de state, el proveedor OIDC de GitHub y los roles de CI.
2. Todo cambio entra por PR a `master`. Los cambios en `infra/envs/prod` se despliegan con el workflow `infra`: plan en el PR, y al hacer merge, plan → aprobación manual → apply.
3. Las fases siguientes se documentan a medida que se implementan.

**Etiquetas:** todos los recursos de AWS llevan `project`, `brand`, `env`, `stack`, `managed-by`, `repository` e `iac-path`, más `component` y `visibility` según el recurso. Las keys van en minúsculas y con guion medio.

Los cambios de cada fase están en [CHANGELOG.md](CHANGELOG.md).

## Autor
Bryan Salcedo, DevOps/CloudOps.

## Licencia
[MIT](LICENSE).
