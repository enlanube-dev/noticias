# noticias · enlanube

[![infra](https://github.com/enlanube-dev/noticias/actions/workflows/infra.yml/badge.svg?branch=master)](https://github.com/enlanube-dev/noticias/actions/workflows/infra.yml)
[![ci](https://github.com/enlanube-dev/noticias/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/enlanube-dev/noticias/actions/workflows/ci.yml)
[![deploy-pipeline](https://github.com/enlanube-dev/noticias/actions/workflows/deploy-pipeline.yml/badge.svg?branch=master)](https://github.com/enlanube-dev/noticias/actions/workflows/deploy-pipeline.yml)
[![site](https://github.com/enlanube-dev/noticias/actions/workflows/site.yml/badge.svg?branch=master)](https://github.com/enlanube-dev/noticias/actions/workflows/site.yml)
[![publish-site](https://github.com/enlanube-dev/noticias/actions/workflows/publish-site.yml/badge.svg?branch=master)](https://github.com/enlanube-dev/noticias/actions/workflows/publish-site.yml)
[![release-please](https://github.com/enlanube-dev/noticias/actions/workflows/release-please.yml/badge.svg?branch=master)](https://github.com/enlanube-dev/noticias/actions/workflows/release-please.yml)
[![Versión](https://img.shields.io/github/v/release/enlanube-dev/noticias?label=versi%C3%B3n)](https://github.com/enlanube-dev/noticias/releases)
[![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![uv](https://img.shields.io/badge/uv-0.13.15-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![Astro](https://img.shields.io/badge/Astro-7.5.2-BC52EE?logo=astro&logoColor=white)](https://astro.build)
[![Node.js](https://img.shields.io/badge/Node.js-26%20LTS-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org)
[![OpenTofu](https://img.shields.io/badge/OpenTofu-1.13.11-FFDA18?logo=opentofu&logoColor=black)](https://opentofu.org)
[![AWS](https://img.shields.io/badge/AWS-serverless-FF9900)](https://aws.amazon.com)
[![CloudFront](https://img.shields.io/badge/CloudFront-S3%20%2B%20OAC-8C4FFF?logo=amazonwebservices&logoColor=white)](https://aws.amazon.com/cloudfront/)
[![Cloudflare DNS](https://img.shields.io/badge/Cloudflare-DNS-F38020?logo=cloudflare&logoColor=white)](https://www.cloudflare.com/dns/)
[![Claude Haiku 5.5](https://img.shields.io/badge/Claude%20Haiku%205.5-OpenRouter-D97757?logo=anthropic&logoColor=white)](https://openrouter.ai/anthropic/claude-haiku-5.5)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**Noticias cloud en español: traducciones y resúmenes automáticos de anuncios oficiales, siempre con link a la fuente. 100% serverless.**

🌐 [noticias.enlanube.dev](https://noticias.enlanube.dev) · primer producto de la marca [enlanube](https://enlanube.dev)

> ✅ En producción: ingesta, resumen y publicación automáticas.

## Qué hace
1. Lee cada hora las fuentes oficiales. Hoy son dos: AWS *What's New* y AWS News Blog.
2. Por cada noticia nueva, genera con un LLM (Claude Haiku 5.5, vía OpenRouter) el título traducido y un resumen en español.
3. Verifica que el resumen no afirme nada que no esté en la fuente. Lo que no pasa queda retenido para revisión manual.
4. Publica un sitio estático con búsqueda, filtros por tema y proveedor y [RSS](https://noticias.enlanube.dev/rss.xml), donde cada noticia tiene su link a la fuente original.

## Reglas editoriales
- **No se inventa nada.** El resumen usa solo el texto de la fuente. Una verificación automática compara regiones, cifras y servicios con el original. Si algo no cuadra, la noticia no se publica y queda en revisión.
- **Toda noticia enlaza a su fuente.**
- **Los nombres de servicios, regiones y términos técnicos no se traducen.**

## Arquitectura

![Diagrama de arquitectura: ingesta, resumen y sitio estático en AWS, con OpenRouter, Cloudflare y GitHub Actions como servicios externos](docs/diagrams/architecture.png)

El diagrama se edita en [diagrams.net](https://www.diagrams.net) desde [architecture.drawio](docs/diagrams/architecture.drawio).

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
    participant OR as OpenRouter<br/>Claude Haiku 5.5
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
    SUM->>DDB: GetItem, sigue solo si está PENDING
    SUM->>OR: Messages API con prompt versionado y texto fuente
    OR-->>SUM: JSON con título, resumen, puntos clave, servicios y regiones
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
    Note over SCH,SUM: una vez al día, el barrido resume lo que siga PENDING hace más de 1 hora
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
    GH->>S3: lee la marca de la última publicación
    alt corrida programada y la marca coincide
        GH->>GH: termina sin publicar
    else hay noticias nuevas, push o ejecución manual
        GH->>DDB: Query del índice by_date, solo PUBLISHED
        GH->>GH: export JSON, astro build y Pagefind
        GH->>S3: s3 sync de assets y páginas
        GH->>CF: invalidación /* y espera a que termine
        GH->>S3: borra assets viejos y guarda la marca nueva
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

    DEV->>GH: PR con cambios en infra/envs o infra/modules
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

**Despliegue del código de las Lambdas** (OpenTofu crea las funciones con un código inicial vacío y no vuelve a tocar el código):

```mermaid
sequenceDiagram
    autonumber
    actor DEV as Autor
    participant GH as GitHub Actions<br/>deploy-pipeline.yml
    participant STS as AWS STS
    participant L as Lambdas<br/>ingest y summarize

    DEV->>GH: merge a master con cambios en pipeline/ o config/
    GH->>GH: uv sync --locked, pytest
    GH->>GH: build_lambda.py: zip reproducible para arm64 y Python 3.15
    GH-->>DEV: espera aprobación en el environment production
    DEV->>GH: aprueba
    GH->>STS: AssumeRoleWithWebIdentity como gh-deploy
    STS-->>GH: credenciales temporales
    GH->>L: UpdateFunctionCode con el mismo zip en ambas
    L-->>GH: CodeSha256 y estado, publicados en el resumen del job
```

### Ingesta (`noticias-ingest`)
- Lee `config/sources.yaml`. Cada fuente declara `provider` (aws, azure, gcp…), `adapter` y `url`.
- Cada adapter convierte su feed en un `Item` normalizado (texto plano, URL canónica sin parámetros de tracking, fecha en UTC). Hay dos:
  - `rss`, genérico: usa el contenido completo (`content:encoded`) si existe y, si no, la descripción. Lo usa el AWS News Blog.
  - `aws_whats_new`: usa la descripción y toma los servicios de las categorías `general:products/...`.
- Solo ingesta noticias de los últimos 7 días (`MAX_AGE_DAYS`). Si una fuente falla, las demás siguen; la ejecución falla solo si fallan todas.
- **Límites ante un feed alterado:**
  - guarda como máximo 50 noticias nuevas por fuente y ejecución (`max_new_per_source`, `MAX_NEW_PER_SOURCE`), las más recientes primero; el resto entra en las ejecuciones siguientes. Cada noticia nueva es una llamada pagada al modelo, así que el tope acota el gasto;
  - descarta las noticias con fecha más de 1 hora en el futuro; entran solas cuando llega su fecha, si siguen en el feed;
  - solo acepta links `https://` del mismo host que el feed;
  - la descarga sigue redirecciones solo hacia `https://` y corta la respuesta en 5 MB.
- El reporte de cada fuente cuenta las noticias descartadas por tope (`capped`) y por fecha futura (`future`).
- Deduplica con un `PutItem` condicional sobre `id = sha256(url canónica)`. Si el ítem ya existe, no se escribe nada y tampoco se dispara el stream.
- Usa `ETag` y `If-Modified-Since` para no descargar feeds que no cambiaron.

### Resumen (`noticias-summarize`)
- Se dispara con DynamoDB Streams, filtrando solo `INSERT`. Que Lambda lea el stream no tiene costo.
- Llama a Claude a través de una interfaz `Summarizer`, con el SDK oficial `anthropic` y la Messages API, vía OpenRouter (`anthropic/claude-haiku-5.5`), que expone una API compatible con la de Anthropic. Pide solo proveedores que respeten todos los parámetros (`require_parameters`) y que no guarden datos (`data_collection: deny`).
- El modelo es configurable (`llm_model_id`) y cambiarlo no toca el pipeline.
- Usa Claude Haiku 5.5 con `effort: low` y salida estructurada con esquema JSON estricto: `{titulo, resumen, puntos_clave[], servicios[], regiones[]}`.
- Antes de llamar al modelo relee el ítem: si ya no está `PENDING`, lo salta. Así un reintento del stream no paga dos veces el mismo resumen.
- Si el modelo rechaza la solicitud o devuelve una respuesta inválida, la noticia queda en `NEEDS_REVIEW`. Los errores de infraestructura (throttling, red) sí se reintentan.
- Lee el stream en lotes de 5, desde el registro más antiguo disponible (`TRIM_HORIZON`). Ante un error corta el lote y reporta solo ese registro; Lambda reintenta 3 veces con bisect y, al agotarse, manda el registro a la DLQ de SQS, que dispara una alarma.
- **Barrido de pendientes:** una vez al día la misma Lambda recibe `{"action": "sweep"}` y resume lo que siga `PENDING` hace más de 1 hora (hasta 50 por ejecución). Cubre lo que el stream no alcanzó a procesar, que solo guarda 24 horas.
- **Revalidación:** `{"action": "recheck"}` vuelve a pasar la verificación sobre las noticias en `NEEDS_REVIEW` que tienen resumen guardado, sin llamar al modelo. Las que ahora pasan se publican; sirve después de corregir un falso positivo en `fidelity.py`.
- **Interruptor `summarize_enabled`** (por defecto `true`): activa el stream y el barrido. Si se apaga, la ingesta sigue guardando noticias en `PENDING` y el barrido las procesa al volver a encenderlo.

### Datos (DynamoDB `noticias`, on-demand)
| Atributo | Descripción |
|---|---|
| `id` (PK) | sha256 de la URL canónica |
| `kind` | tipo de ítem: `news`, `source` o `meta` |
| `provider`, `source` | p. ej. `aws`, `aws-whats-new` |
| `url`, `published_at`, `title_en`, `source_text` | datos originales (`source_text` se guarda para auditoría) |
| `categories` | categorías del feed (servicios, temas) |
| `title_es`, `summary_es`, `key_points`, `services`, `regions` | salida del LLM |
| `status` | `PENDING` · `PUBLISHED` · `NEEDS_REVIEW` |
| `model_id`, `prompt_version`, `fidelity_issues` | trazabilidad |
| `created_at`, `summarized_at`, `rechecked_at` | fechas de ingesta, resumen y revalidación |
| `feed` | clave del índice `by_date`; solo la tienen las noticias publicadas |
| `review`, `reviewed_at`, `discarded_at`, `requeued_at` | revisión manual (`approved` o `discarded`) |

- GSI `by_date`: (`feed` = "ALL", `published_at`), para listar en orden cronológico. `feed` solo se escribe al publicar, así que el índice contiene únicamente noticias `PUBLISHED`.
- Ítem `META#last_change`: indica que hay algo nuevo para publicar.
- Ítems `SOURCE#<id>`: guardan el `ETag` y el `Last-Modified` de cada feed.

### Sitio
- Astro genera HTML estático a partir de un JSON exportado de DynamoDB en tiempo de build. `pipeline/scripts/export_news.py` lee las noticias `PUBLISHED` desde el índice `by_date` y escribe `site/data/news.json` (ignorado por git). El texto original del feed no se exporta: el sitio solo publica el resumen y el enlace a la fuente.
- **Direcciones estables:** cada noticia vive en `/noticias/aaaa/mm/<slug>/`, con el slug tomado de la URL de la fuente. Si dos noticias chocan, la más antigua conserva la dirección y la nueva suma un sufijo con su id, así que una dirección publicada no cambia.
- **Páginas:**
  - portada paginada (20 por página), con las noticias agrupadas por día en una línea de tiempo;
  - una página por noticia;
  - listado por proveedor (`/proveedor/aws/`) y por tema (`/tema/networking/`, solo para los temas que tienen noticias);
  - búsqueda (`/buscar/`) con la Component UI de Pagefind. Indexa el resumen, los puntos clave, los servicios y las regiones, así que se puede buscar por código, por ejemplo `us-east-1`;
  - `/rss.xml` con las últimas 50, `sitemap-index.xml` y una página 404.
- **Temas y estado:** los datos no traen categoría, así que el sitio la calcula en el build (`site/src/lib/temas.ts`):
  - busca nombres de servicios en el título original y, si no encuentra ninguno, en la lista de servicios, siguiendo un orden fijo de temas (Inteligencia artificial, Bases de datos, Storage, Networking, Seguridad, Serverless, Compute, DevOps). Cada tema tiene un solo nombre en todo el sitio: filtros, insignias, menú y columna lateral;
  - si nada coincide, la noticia queda sin tema; no se le asigna uno a la fuerza;
  - el estado *Disponibilidad general* o *Preview* solo aparece cuando el título original lo dice explícitamente.
- **Diseño "Cloud Editorial":**
  - los tokens de color, tipografía, radios y transiciones viven como custom properties en `site/src/styles/global.css`;
  - el tema oscuro es el predeterminado, y hay claro y "sistema" con `light-dark()`;
  - tipografías autohospedadas con la API de fuentes de Astro: Geist (marca y titulares), Inter (texto) y JetBrains Mono (fechas, horas y códigos);
  - íconos de Lucide (`@lucide/astro`), que se renderizan como SVG en el build y no agregan JavaScript;
  - un solo color de acento (`--accent`) para los íconos e insignias de tema, *Preview* y los estados activos. Además del acento solo quedan el color de cada proveedor (naranja para AWS) y el verde de *Disponibilidad general* y del indicador de actualización;
  - todo el texto cumple contraste AA en ambos temas; el `--text-secondary` claro es `#5E6E84` en lugar de `#64748B` para llegar a 4,5:1 sobre `--surface-hover`.
- **JavaScript:**
  - `public/tema.js` (unos 3 KB) aplica el tema guardado antes de pintar, sin parpadeo, maneja el botón de tema, el atajo Ctrl/⌘ + K hacia la búsqueda y el cierre del menú Explorar;
  - es un archivo externo porque la CSP no admite scripts inline. Sin JavaScript, el sitio queda en tema oscuro, el menú Explorar funciona igual (es un `<details>`) y el botón de tema no aparece;
  - Pagefind solo se carga en `/buscar/`.
- Cada noticia muestra el título original, los puntos clave, servicios y regiones (nombre oficial y código), el enlace a la fuente y un aviso de que el resumen es automático, con el modelo y la versión del prompt.

### Hosting y DNS
- **S3 privado** (`enlanube-noticias-site-prod`): bloqueo de acceso público, `BucketOwnerEnforced`, cifrado SSE-S3. La bucket policy solo deja leer a la distribución de CloudFront (OAC con SigV4, condicionado por `AWS:SourceArn`) y rechaza todo pedido sin TLS.
- **CloudFront** con HTTP/2 y HTTP/3, IPv6, `PriceClass_All` (los lectores están sobre todo en Latinoamérica y el free tier cubre el tráfico de cualquier edge) y política TLS `TLSv1.2_2025`. Las respuestas 403 y 404 de S3 se sirven como `/404.html` con código 404.
- **CloudFront Function** (`viewer-request`):
  - un host distinto del canónico responde 301 a `https://noticias.enlanube.dev`;
  - una ruta que termina en `/` sirve su `index.html`;
  - una ruta sin extensión responde 301 a la misma ruta con barra final, conservando el query string. El `Location` siempre es absoluto (`https://noticias.enlanube.dev/...`), así una ruta como `//otro.dominio/x` no puede redirigir fuera del sitio.
- **Headers de seguridad** (response headers policy):
  - HSTS de 2 años con subdominios;
  - CSP con `default-src 'self'`. Pagefind necesita `'wasm-unsafe-eval'` en `script-src` y `worker-src 'self'`, y la API de fuentes de Astro inyecta un `<style>`, de ahí `'unsafe-inline'` solo en `style-src`;
  - `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` y `Cross-Origin-Opener-Policy`;
  - se quita el header `Server: AmazonS3` del origen (CloudFront agrega el suyo, `Server: CloudFront`, y no se puede quitar).
- **Caché:** los assets con hash (`/_astro/`) van con `max-age` de un año e `immutable`. Las páginas van con 5 minutos en el navegador y un año en CloudFront, que se invalida completo (`/*`) en cada publicación.
- **Certificado ACM** en `us-east-1`, validado por DNS con registros que OpenTofu crea en Cloudflare.
- **Cloudflare** (`enlanube.dev`):
  - `noticias` es un CNAME a la distribución, sin proxy, para que TLS y caché los maneje CloudFront;
  - `news` va con proxy a una dirección reservada (`100::`) y una Redirect Rule responde 301 a `https://noticias.enlanube.dev`, conservando la ruta y el query string.

### Publicación (`publish-site`)
- Está programado cada hora a los :15, en cada merge que toca el sitio o el export, y a mano. GitHub no garantiza los horarios de `schedule` y omite corridas: en la práctica pasan varias horas entre una publicación programada y la siguiente. Para publicar algo en el momento, se corre a mano.
- En las corridas programadas compara `META#last_change` con una marca guardada en el bucket (`.publish/last-change`) y, si no cambió nada, termina sin construir.
- Exporta las noticias, construye el sitio, sube primero los assets y después las páginas (con `--delete`), invalida `/*` y espera a que la invalidación termine antes de borrar los assets viejos.
- Usa el rol `noticias-gh-publish`, que solo confía en la rama `master`: lectura de la tabla, escritura en el bucket del sitio e invalidaciones de esa distribución.

### Fidelidad: "no inventar"
1. **Prompt versionado** (`prompts/v4.md`; cada versión queda en el repo): pide usar solo el texto de la fuente, omitir lo que no esté (sin completar), y dejar sin traducir los nombres de servicios, regiones y términos técnicos. El título siempre va en español, aunque empiece con el nombre de un servicio.
2. **Salida estructurada** con un esquema JSON.
3. **Verificación determinista** (`fidelity.py`): lo que el resumen afirma tiene que estar en la fuente. Si algo no está, la noticia queda en `NEEDS_REVIEW` con el detalle en `fidelity_issues` y no se publica.
   - **Regiones:** cada código de región y cada nombre oficial de región de la salida, como lo publica `botocore`. Un código también vale si la fuente trae su nombre ("ap-northeast-1" = "Asia Pacific (Tokyo)"), incluso agrupado por zona ("US East (N. Virginia, Ohio)") y sin importar los acentos ("São Paulo" = "Sao Paulo"). Los países, zonas y ciudades escritos en español ("Japón", "Europa", "Bombay") tienen que corresponder a un nombre, una ciudad o una región de la fuente.
   - **Cifras:** cada número, también los escritos en palabras en español ("cinco", "doce", "el doble", "10 mil"). Se compara su valor: `99,95` = `99.95` y `1.000` = `1,000`, pero `1.5` no es `15` ni `5`. En la fuente valen las formas en palabras en inglés (`three` = `3`, `both` = `2`, `1.5 million` = `1,5 millones`). El `uno` y el `una` no se revisan, porque en español también son artículos.
   - **Servicios y nombres:** cada nombre "Amazon/AWS X", completo: si el comienzo está en la fuente, las palabras que siguen también tienen que estar ("Amazon Bedrock Quantum Edition" se marca). También cada nombre con forma técnica (`DynamoDB`, `EC2`, `IAM`) y cada palabra con mayúscula que sea un producto de AWS conocido (los servicios de `botocore` y una lista corta como Aurora o Fargate), aunque no lleve prefijo. Se acepta el plural de la fuente ("AWS SDK" = "AWS SDKs") y las siglas en español (`IA` = `AI`, `EE. UU.` = `US`). Las palabras en español con mayúscula, como un nombre traducido ("Entorno de Vista Previa"), no se revisan.
   - **Listas:** cada entrada de `servicios` tiene que aparecer como término completo en la fuente (sin cortar palabras, aunque vale dentro de un compuesto con guion como "Graviton5-based") y cada entrada de `regiones`, como código o nombre. Antes de verificar, la lista `regiones` se normaliza a códigos: si el modelo devuelve nombres, se convierten con la misma tabla, y lo que no es una región concreta ("AWS GovCloud (US)") se descarta.
   - **Título:** se marca un título que quedó igual al original en inglés.
4. **Trazabilidad**: cada noticia registra `model_id` y `prompt_version`.
5. **Revisión manual** (`scripts/review.py`): lo que queda en `NEEDS_REVIEW` no se publica hasta que alguien lo revisa. Ver [Revisión de noticias retenidas](#revisión-de-noticias-retenidas).

### Etiquetas
Todos los recursos de AWS llevan `project`, `brand`, `env`, `stack`, `managed-by`, `repository` e `iac-path`, más `component` y `visibility` según el recurso. Las keys van en minúsculas y con guion medio.

### Extensibilidad
Para agregar una fuente nueva, como Azure Updates o GCP Release Notes, se agrega una entrada en `config/sources.yaml`. Solo hace falta un adapter nuevo si el feed tiene particularidades. El sitio ya reconoce los proveedores `aws`, `azure` y `gcp`.

Para un proveedor distinto de AWS también hay que ampliar la verificación de fidelidad (`regions.py` y `lexicon.py`) y los temas del sitio (`temas.ts`): hoy solo conocen regiones y servicios de AWS.

## Seguridad
El modelo de amenazas, con los controles y dónde se aplica cada uno, está en [docs/THREAT-MODEL.md](docs/THREAT-MODEL.md).

- **GitHub → AWS** por OIDC, sin access keys. Hay tres roles con alcance mínimo: plan (PRs), deploy (environment `production`, con aprobación manual) y publish.
- **Permissions boundary** en todos los roles del producto. CI no puede crear roles sin el boundary ni modificarlo.
- **State de OpenTofu** en un bucket S3 privado, versionado y cifrado, con lock nativo. La versión vigente nunca expira y nadie puede borrar versiones.
- **Repo público sin secretos:** nada de state, tfvars ni credenciales en git; el plan viaja cifrado y el account ID se oculta en los logs de Actions.
- **Bucket del sitio** privado, accesible solo vía OAC y solo con TLS. Headers de seguridad (CSP, HSTS y otros) desde CloudFront; detalle en [Hosting y DNS](#hosting-y-dns).
- **Prompt injection** desde los feeds: el texto RSS se trata como dato, el modelo no tiene herramientas y la verificación de fidelidad filtra la salida.
- **Excepciones a "sin llaves"**:
  - el provider de Cloudflare usa un API token acotado a la zona `enlanube.dev` (DNS y reglas), guardado como secret de GitHub;
  - la API key de OpenRouter vive en SSM Parameter Store (`SecureString`, `/noticias/openrouter-api-key`). Se crea a mano, nunca pasa por OpenTofu, el state ni los logs, y solo la Lambda de resumen puede leerla. La key tiene un límite de gasto mensual en OpenRouter.

## Costo
Meta: **menos de USD 5 al mes**. Estimación: **USD 0,25 a 1 al mes**, casi todo en el modelo.

Supuestos: entre 350 y 450 noticias al mes (unas 3 veces más durante re:Invent), cada una con unos 2.000 tokens de entrada y 500 de salida. La ingesta corre cada hora y el sitio se reconstruye solo cuando hay cambios.

| Recurso | Uso | USD/mes |
|---|---|---|
| Claude Haiku 5.5 vía OpenRouter (USD 0,10 entrada / 0,50 salida por millón de tokens, sin recargo; 5,5% al comprar créditos) | ~0,8M tokens de entrada, ~0,2M de salida | ~0,20 (pico ~0,60) |
| SSM Parameter Store | 1 parámetro `SecureString` estándar | 0 |
| Lambda | ~1.200 invocaciones, 256 MB, arm64 | 0 (free tier) |
| EventBridge Scheduler | ~730 invocaciones | 0 (14M gratis) |
| DynamoDB on-demand + Streams + PITR | < 100 MB, pocos miles de escrituras | ~0,02 |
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
| Secrets Manager | USD 0,40 por secreto. La única key (OpenRouter) va en SSM Parameter Store estándar: no necesita rotación automática |
| KMS CMK | USD 1/mes. Se usan las llaves administradas por AWS (SSE-S3, la de DynamoDB) |
| Tabla DynamoDB para locks de OpenTofu | El lockfile nativo de S3 (`use_lockfile`) la reemplaza |
| Builds en CodeBuild | Se usa GitHub Actions, gratis en un repo público |

**Protección:** AWS Budgets avisa por email al llegar a USD 3 y a USD 5, y cuando el pronóstico del mes supera los USD 5. Las alarmas de la DLQ, de errores de Lambda y de atraso del stream ayudan a detectar bucles de reintentos que dispararían el gasto en el modelo. El gasto en OpenRouter no pasa por AWS Budgets: lo acota el límite mensual de la key.

## Decisiones de diseño
Las decisiones principales y sus alternativas están en [docs/adr/](docs/adr/): OpenTofu como IaC, hosting en S3 + CloudFront y el modelo LLM con verificación de fidelidad.

## Stack
OpenTofu · Python (Lambda) · Amazon DynamoDB · Claude Haiku 5.5 (OpenRouter) · Astro + Pagefind · S3 + CloudFront · GitHub Actions con OIDC, sin access keys · Cloudflare DNS.

Siempre se usan las últimas versiones estables, fijadas en los lockfiles y en los workflows.

## Estructura
```
config/      fuentes (sources.yaml)
pipeline/    código Python de las Lambdas (ingesta, resumen, fidelidad), tests, build, evaluación y revisión manual
site/        sitio estático (Astro + Pagefind) y datos de ejemplo para CI
infra/       OpenTofu: bootstrap/, modules/, envs/prod/
docs/        diagrama de arquitectura (diagrams.net), ADRs y modelo de amenazas
.github/     workflows de CI, despliegue, publicación y versionado, y Dependabot
```

## Puesta en marcha
Para montar el proyecto desde cero, en este orden:

1. **Cuenta AWS estándar** (no un *project* de la nueva experiencia de AWS) y apply local de `infra/bootstrap`: crea el bucket de state, el proveedor OIDC de GitHub, el permissions boundary y los roles de CI. Ningún workflow lo despliega, así que cada cambio posterior en esa carpeta también se aplica a mano.
2. **Secrets de GitHub:**

   | Secret | Dónde | Valor |
   |---|---|---|
   | `AWS_PLAN_ROLE_ARN` | repo y Dependabot | output `gh_plan_role_arn` del bootstrap |
   | `AWS_DEPLOY_ROLE_ARN` | environment `production` | output `gh_deploy_role_arn` del bootstrap |
   | `TOFU_PLAN_PASSPHRASE` | repo y Dependabot | passphrase que cifra el plan |
   | `ALERT_EMAIL` | repo y Dependabot | email que recibe las alarmas y las alertas de presupuesto |
   | `CLOUDFLARE_API_TOKEN` | repo y Dependabot | token del paso 4 |
   | `AWS_PUBLISH_ROLE_ARN` | repo | output del paso 7 |

3. **API key de OpenRouter:** crear una key con límite de gasto mensual en openrouter.ai y guardarla en SSM (se pide sin eco, para que no quede en el historial):

   ```sh
   read -rs OPENROUTER_API_KEY
   aws ssm put-parameter --name /noticias/openrouter-api-key --type SecureString --value "$OPENROUTER_API_KEY"
   ```
4. **Token de Cloudflare:** en el dashboard de Cloudflare, un API token personalizado con permisos `Zone > DNS > Edit` y `Zone > Single Redirect > Edit`, limitado a la zona `enlanube.dev` y con vencimiento. Lo usan el plan y el apply del workflow `infra`. Para un plan local se exporta sin eco:

   ```sh
   read -rs CLOUDFLARE_API_TOKEN && export CLOUDFLARE_API_TOKEN
   ```

   En Windows (PowerShell), solo para la sesión actual:

   ```powershell
   $t = Read-Host -AsSecureString "Token de Cloudflare"
   $env:CLOUDFLARE_API_TOKEN = [Net.NetworkCredential]::new('', $t).Password
   Remove-Variable t
   ```
   Antes del primer apply conviene revisar que la zona no tenga otra regla en la fase `http_request_dynamic_redirect` ni registros CAA que excluyan a Amazon.
5. **Infraestructura:** los cambios en `infra/envs/prod` e `infra/modules` entran por PR a `master` y los despliega el workflow `infra`: plan en el PR y, al hacer merge, plan → aprobación manual → apply. Después del primer apply, AWS manda un email para confirmar la suscripción a SNS; hay que aceptarlo.
6. **Código de las Lambdas:** correr el workflow `deploy-pipeline` (también corre solo en cada merge que toca `pipeline/` o `config/`). Si corre antes de que existan las funciones, falla y basta con repetirlo.
7. **Publicación del sitio**, con los outputs de `infra/envs/prod`:
   - secret `AWS_PUBLISH_ROLE_ARN` del repo, con `publish_role_arn`;
   - variables `SITE_BUCKET` (`site_bucket`) y `SITE_DISTRIBUTION_ID` (`site_distribution_id`) del repo.

   Después se corre `publish-site` a mano una vez. De ahí en adelante corre solo.

8. **Versionado:** `release-please` necesita dos ajustes del repo.
   - En *Settings → Actions → General*, activar *Allow GitHub Actions to create and approve pull requests*. Si aparece bloqueado, primero se activa en la organización.
   - En *Settings → General → Pull Requests*, dejar activo solo *Allow squash merging*, con *Pull request title* como mensaje. Con un merge commit, GitHub repite el título del PR y cada cambio sale dos veces en el changelog.

## Operación
### Procesar pendientes
El barrido diario resume solo lo que siga `PENDING`. Para no esperar, se puede invocar a mano:

```sh
aws lambda invoke --function-name noticias-summarize --cli-binary-format raw-in-base64-out --payload '{"action": "sweep", "min_age_minutes": 0}' respuesta.json
```

### Revalidar después de cambiar la verificación
Tras desplegar un cambio en `fidelity.py`, las noticias que quedaron en revisión por falsos positivos se publican sin volver a pagar el modelo:

```sh
aws lambda invoke --function-name noticias-summarize --cli-binary-format raw-in-base64-out --payload '{"action": "recheck"}' respuesta.json
```

### Revisión de noticias retenidas
`scripts/review.py` lee y cambia la tabla con las credenciales locales (`--profile`). Cada noticia se nombra por su id, por un prefijo de al menos 6 caracteres o por la URL de la fuente. Las acciones que cambian algo muestran la noticia y piden confirmación (`--yes` la omite).

```sh
cd pipeline
uv run python scripts/review.py --profile <perfil> list                # cola, con los problemas de cada una
uv run python scripts/review.py --profile <perfil> show <id>           # resumen, problemas y texto de la fuente
uv run python scripts/review.py --profile <perfil> approve <id>        # publica el resumen tal como está
uv run python scripts/review.py --profile <perfil> requeue <id> --now  # borra el resumen y lo vuelve a pedir
uv run python scripts/review.py --profile <perfil> discard <id>        # la saca de la cola sin publicarla
```

- **`approve`:** solo para una noticia en revisión que tenga resumen. Queda `PUBLISHED` con `review = approved`, conserva sus `fidelity_issues` como registro y el sitio la toma en la próxima corrida de `publish-site`.
- **`requeue`:** vale para una noticia en revisión o ya publicada. Borra el resumen y la deja `PENDING`; si estaba publicada, sale del sitio hasta que el nuevo resumen pase la verificación. La resume el barrido diario o, con `--now`, un barrido invocado en el momento (paga una llamada al modelo por cada noticia pendiente).
- **`discard`:** la noticia sigue en `NEEDS_REVIEW` pero sale de la cola y `recheck` ya no la revalida. `list --all` la muestra, y un `approve` posterior la publica igual.

## Desarrollo
### Pipeline
Requiere [uv](https://docs.astral.sh/uv/) 0.13.15 o superior; uv instala Python 3.15 si no está.

```sh
cd pipeline
uv sync --locked
uv run ruff check . && uv run ruff format --check .
uv run pytest
uv audit --locked --preview-features audit-command
```

El workflow `ci` corre lo mismo en cada PR que toca `pipeline/` o `config/`. Los tests usan fixtures reales recortadas de los feeds (`pipeline/tests/fixtures/feeds/`) y DynamoDB simulado con moto; no llaman a AWS.

**Evaluación de calidad.** `scripts/eval_summaries.py` descarga los feeds, resume unas 15 noticias reales y escribe un reporte con la fuente y el resumen lado a lado en `reports/` (ignorado por git). Usa OpenRouter, con la key en la variable de entorno `OPENROUTER_API_KEY`:

```sh
cd pipeline
read -rs OPENROUTER_API_KEY && export OPENROUTER_API_KEY
uv run python scripts/eval_summaries.py --limit 15
```

Para incluir siempre una noticia puntual, como un caso que falló en producción, se agrega `--url <url de la fuente>` (repetible). La noticia tiene que seguir en el feed.

### Sitio web
Requiere Node.js 26 LTS (`site/.nvmrc`). Para trabajar con las noticias reales, primero se exportan desde DynamoDB:

```sh
cd pipeline
uv run python scripts/export_news.py --profile <perfil>
cd ../site
npm ci
npm run check
npm run build
npm run preview
```

`npm run build` corre `astro build` y después indexa `dist/` con Pagefind, así que la búsqueda solo funciona en el build (`npm run preview`), no en `npm run dev`. Sin acceso a AWS, `cp fixtures/news.json data/news.json` usa 8 noticias de ejemplo; es lo que hace el workflow `site` en cada PR, que además corre `npm audit` y comprueba que se generó una página por noticia.

`css-select` y `css-what` están forzados a 7.0.0 y 8.1.0 con `overrides` en `package.json`: `svgo` (dependencia de Astro) todavía pide versiones anteriores, que tienen vulnerabilidades o traen un `domutils` vulnerable. El sitio no optimiza SVG en el build, así que el cambio no lo afecta.

### Versiones
El repo tiene una sola versión, con tags `vX.Y.Z`, que maneja [release-please](https://github.com/googleapis/release-please) a partir de los [Conventional Commits](https://www.conventionalcommits.org/es/v1.0.0/). Los PR se mezclan con *Squash and merge*, así que el título del PR es el commit que cuenta:

| Título del PR | Versión |
|---|---|
| `fix:`, `perf:` | sube el parche (1.0.0 → 1.0.1) |
| `feat:` | sube la menor (1.0.0 → 1.1.0) |
| `feat!:`, `fix!:` | sube la mayor (1.0.0 → 2.0.0) |
| `chore:`, `docs:`, `ci:`, `style:`, `refactor:`, `test:`, `build:` | no genera versión por sí solo |

En cada push a `master`, el workflow `release-please` crea o actualiza un PR con la próxima versión y su entrada en el CHANGELOG. Al mezclar ese PR se crean el tag y la release en GitHub.

La versión no controla los despliegues: cada merge a `master` se despliega como siempre, y mezclar el PR de versión no despliega nada. La versión de `pipeline/pyproject.toml` es interna y no se actualiza.

## Cambios
El historial está en [CHANGELOG.md](CHANGELOG.md) y las versiones, en [Releases](https://github.com/enlanube-dev/noticias/releases).

## Autor
Bryan Salcedo, DevOps/CloudOps.

## Licencia
[MIT](LICENSE).
