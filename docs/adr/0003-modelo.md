# ADR 0003: Modelo LLM y control de fidelidad

- **Estado:** aceptada; el proveedor vigente es OpenRouter, no Amazon Bedrock (ver las actualizaciones al final)
- **Fecha:** 2026-12-10

## Contexto
Cada noticia necesita un título traducido y un resumen en español fieles a la fuente. Las reglas no negociables son no inventar, no traducir nombres de servicios ni regiones, y mantener un costo mínimo.

## Decisión
- **Modelo:** Claude Haiku 5.5 en Amazon Bedrock. El ID se pasa por variable (`bedrock_model_id`) y se usa `effort: low`.
- **Salida estructurada** en JSON con esquema fijo.
- **Interfaz `Summarizer`**: el pipeline no conoce el proveedor del modelo.
- **Verificación de fidelidad determinista** posterior al LLM. Si falla, la noticia queda en `NEEDS_REVIEW` y no se publica.
- **Prompt versionado** (`prompt_version` se guarda con cada noticia).

## Razones
- Haiku 5.5 tiene buena calidad en español y entiende la terminología técnica de AWS, a un costo de centavos al mes con este volumen.
- La regla "no inventar" no puede depender solo del prompt. La verificación determinista la vuelve comprobable.

## Consecuencias
- Hay que completar una vez el formulario de caso de uso de Anthropic en Bedrock.
- Cambiar de modelo, por ejemplo a Amazon Nova, solo requiere otra implementación de `Summarizer` y volver a correr la evaluación golden.

## Actualización 2026-12-13: OpenRouter como proveedor
AWS dejó en 0 la cuota de tokens de Claude Haiku 5.5 en Bedrock para la cuenta y rechazó el aumento.

**Decisión:** el mismo modelo, Claude Haiku 5.5, vía OpenRouter (`anthropic/claude-haiku-5.5`). Bedrock queda como alternativa seleccionable con `llm_provider`.

**Alternativas consideradas:**
- **Apelar la cuota de Bedrock:** sin plazo ni garantía en una cuenta nueva.
- **Claude Platform on AWS:** IAM y facturación de AWS, pero exige crear otra organización de Anthropic y parte con límites bajos.
- **API directa de Anthropic:** equivalente a OpenRouter, pero sin créditos ya disponibles.

**Razones:** OpenRouter expone la Messages API de Anthropic, así que el código sigue usando el SDK oficial `anthropic`. El precio por token es el mismo que en Anthropic, no guarda prompts por defecto y ya había créditos.

**Consecuencias:**
- **Hay una API key.** Va en SSM Parameter Store (`SecureString`), creada a mano y legible solo por la Lambda de resumen.
- **El gasto en OpenRouter no pasa por AWS Budgets:** lo acota el límite mensual de la key.
- **OpenRouter queda en el camino de los datos.** Son anuncios públicos, sin datos personales. Se piden proveedores sin recolección de datos (`data_collection: deny`) y que respeten todos los parámetros (`require_parameters`).

## Actualización 2026-12-25: Bedrock se retira
AWS confirmó que no aprueba el aumento de cuota de Claude Haiku 5.5 en Bedrock y que insistir con el mismo caso no cambia el resultado.

**Decisión:** OpenRouter es el único proveedor. Se elimina la alternativa de Bedrock del código, de las dependencias y de los permisos IAM, y con ella `llm_provider`.

**Consecuencia:** volver a Bedrock exige otra implementación de `Summarizer` y sus permisos, incluido el permissions boundary del bootstrap.
