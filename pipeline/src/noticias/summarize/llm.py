import json
import re
from importlib import resources
from typing import Any, Protocol

from anthropic import Anthropic, AnthropicBedrockMantle

from noticias.models import Item, Summary
from noticias.regions import to_codes

PROMPT_VERSION = "v3"
OPENROUTER = "openrouter"
BEDROCK = "bedrock"
PROVIDERS = (OPENROUTER, BEDROCK)
DEFAULT_MODEL_IDS = {
    OPENROUTER: "anthropic/claude-haiku-5.5",
    BEDROCK: "anthropic.claude-haiku-5-5",
}
OPENROUTER_BASE_URL = "https://openrouter.ai/api"
OPENROUTER_HEADERS = {
    "HTTP-Referer": "https://noticias.enlanube.dev",
    "X-Title": "noticias enlanube",
}
OPENROUTER_ROUTING = {
    "provider": {"require_parameters": True, "data_collection": "deny"},
}
DEFAULT_EFFORT = "low"
DEFAULT_MAX_TOKENS = 4096

SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string"},
        "resumen": {"type": "string"},
        "puntos_clave": {"type": "array", "items": {"type": "string"}},
        "servicios": {"type": "array", "items": {"type": "string"}},
        "regiones": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["titulo", "resumen", "puntos_clave", "servicios", "regiones"],
    "additionalProperties": False,
}

CLOSING_TAGS = re.compile(r"</\s*(fuente|titulo|texto)\s*>", re.IGNORECASE)


class SummaryError(RuntimeError):
    pass


class SummaryRefusedError(SummaryError):
    pass


class Summarizer(Protocol):
    @property
    def model_id(self) -> str: ...

    @property
    def prompt_version(self) -> str: ...

    def summarize(self, item: Item) -> Summary: ...


def load_prompt(version: str = PROMPT_VERSION) -> str:
    prompt = resources.files("noticias.summarize").joinpath("prompts", f"{version}.md")
    return prompt.read_text(encoding="utf-8")


def strip_closing_tags(value: str) -> str:
    previous = None
    while previous != value:
        previous, value = value, CLOSING_TAGS.sub("", value)
    return value


def render_source(item: Item) -> str:
    title = strip_closing_tags(item.title_en)
    text = strip_closing_tags(item.source_text)
    return f"<fuente>\n<titulo>{title}</titulo>\n<texto>\n{text}\n</texto>\n</fuente>"


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SummaryError(f"campo vacío o inválido: {field}")
    return " ".join(value.split())


def _texts(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise SummaryError(f"campo inválido: {field}")
    cleaned = (" ".join(entry.split()) for entry in value if isinstance(entry, str))
    return tuple(dict.fromkeys(entry for entry in cleaned if entry))


def parse_summary(raw: str) -> Summary:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        raise SummaryError("la respuesta no es JSON válido") from error
    if not isinstance(data, dict):
        raise SummaryError("la respuesta no es un objeto JSON")
    return Summary(
        title_es=_text(data.get("titulo"), "titulo"),
        summary_es=_text(data.get("resumen"), "resumen"),
        key_points=_texts(data.get("puntos_clave"), "puntos_clave"),
        services=_texts(data.get("servicios"), "servicios"),
        regions=to_codes(_texts(data.get("regiones"), "regiones")),
    )


class ClaudeSummarizer:
    def __init__(
        self,
        client: Any,
        model_id: str,
        *,
        effort: str = DEFAULT_EFFORT,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        prompt_version: str = PROMPT_VERSION,
        extra_body: dict[str, Any] | None = None,
    ) -> None:
        self._client = client
        self._extra_body = extra_body
        self._model_id = model_id
        self._effort = effort
        self._max_tokens = max_tokens
        self._prompt_version = prompt_version
        self._system = load_prompt(prompt_version)
        self.last_usage: Any = None

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def prompt_version(self) -> str:
        return self._prompt_version

    def summarize(self, item: Item) -> Summary:
        response = self._client.messages.create(
            model=self._model_id,
            max_tokens=self._max_tokens,
            system=self._system,
            messages=[{"role": "user", "content": render_source(item)}],
            output_config={
                "effort": self._effort,
                "format": {"type": "json_schema", "schema": SUMMARY_SCHEMA},
            },
            extra_body=self._extra_body,
        )
        self.last_usage = response.usage
        if response.stop_reason == "refusal":
            raise SummaryRefusedError("el modelo rechazó la solicitud")
        if response.stop_reason != "end_turn":
            raise SummaryError(f"respuesta incompleta: {response.stop_reason}")
        raw = "".join(block.text for block in response.content if block.type == "text")
        return parse_summary(raw)


def build_openrouter_summarizer(api_key: str, model_id: str | None = None) -> ClaudeSummarizer:
    if not api_key:
        raise ValueError("falta la API key de OpenRouter")
    client = Anthropic(
        base_url=OPENROUTER_BASE_URL,
        auth_token=api_key,
        default_headers=OPENROUTER_HEADERS,
    )
    return ClaudeSummarizer(
        client, model_id or DEFAULT_MODEL_IDS[OPENROUTER], extra_body=OPENROUTER_ROUTING
    )


def build_bedrock_summarizer(
    region: str, model_id: str | None = None, profile: str | None = None
) -> ClaudeSummarizer:
    client = AnthropicBedrockMantle(aws_region=region, aws_profile=profile)
    return ClaudeSummarizer(client, model_id or DEFAULT_MODEL_IDS[BEDROCK])


def build_summarizer(
    provider: str,
    *,
    region: str | None = None,
    model_id: str | None = None,
    api_key: str | None = None,
    profile: str | None = None,
) -> ClaudeSummarizer:
    if provider == OPENROUTER:
        return build_openrouter_summarizer(api_key or "", model_id)
    if provider == BEDROCK:
        if not region:
            raise ValueError("Bedrock requiere una región")
        return build_bedrock_summarizer(region, model_id, profile)
    raise ValueError(f"proveedor desconocido: {provider!r} (opciones: {', '.join(PROVIDERS)})")
