import re
from pathlib import Path

import yaml

from noticias.models import Source
from noticias.sources import ADAPTERS

ID_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FIELDS = ("id", "name", "provider", "adapter", "url")


class ConfigError(ValueError):
    pass


def _source(entry: object, position: int) -> Source:
    if not isinstance(entry, dict):
        raise ConfigError(f"la fuente #{position} no es un objeto")
    missing = [field for field in FIELDS if not isinstance(entry.get(field), str)]
    if missing:
        raise ConfigError(f"a la fuente #{position} le faltan campos: {', '.join(missing)}")
    source = Source(**{field: entry[field].strip() for field in FIELDS})
    if not ID_PATTERN.match(source.id):
        raise ConfigError(f"id inválido: {source.id!r}")
    if not ID_PATTERN.match(source.provider):
        raise ConfigError(f"provider inválido en {source.id}: {source.provider!r}")
    if source.adapter not in ADAPTERS:
        raise ConfigError(f"adapter desconocido en {source.id}: {source.adapter!r}")
    if not source.url.startswith("https://"):
        raise ConfigError(f"la url de {source.id} debe usar https")
    return source


def load_sources(path: str | Path) -> tuple[Source, ...]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    entries = data.get("sources") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ConfigError("no hay fuentes configuradas")
    sources = tuple(_source(entry, position) for position, entry in enumerate(entries, 1))
    ids = [source.id for source in sources]
    duplicated = sorted({source_id for source_id in ids if ids.count(source_id) > 1})
    if duplicated:
        raise ConfigError(f"ids duplicados: {', '.join(duplicated)}")
    return sources
