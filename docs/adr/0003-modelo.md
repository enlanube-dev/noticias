# ADR 0003: Modelo LLM y control de fidelidad

- **Estado:** aceptada (el ID del modelo y su precio se verifican al habilitarlo)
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
