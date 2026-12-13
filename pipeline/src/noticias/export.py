import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from noticias.models import Source
from noticias.regions import region_labels, to_codes

SLUG_INVALID = re.compile(r"[^a-z0-9]+")
SLUG_MAX = 80
SUFFIXES = (".html", ".htm")
SUFFIX_SIZES = (8, 16, 64)


class ExportError(ValueError):
    pass


def source_slug(url: str) -> str:
    last = urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1].casefold()
    for suffix in SUFFIXES:
        last = last.removesuffix(suffix)
    return SLUG_INVALID.sub("-", last).strip("-")[:SLUG_MAX].rstrip("-")


def _published_at(record: Mapping[str, Any]) -> datetime:
    return datetime.fromisoformat(record["published_at"]).astimezone(UTC)


def _path(record: Mapping[str, Any], taken: set[str]) -> str:
    published = _published_at(record)
    slug = source_slug(record["url"]) or record["id"][:12]
    base = f"{published:%Y/%m}/{slug}"
    candidates = (base, *(f"{base}-{record['id'][:size]}" for size in SUFFIX_SIZES))
    path = next((candidate for candidate in candidates if candidate not in taken), None)
    if path is None:
        raise ExportError(f"no hay una dirección libre para {record['id']}")
    taken.add(path)
    return path


def _entry(record: Mapping[str, Any], path: str, sources: Mapping[str, Source]) -> dict[str, Any]:
    source = sources.get(record["source"])
    if source is None:
        raise ExportError(f"fuente desconocida en {record['id']}: {record['source']}")
    return {
        "id": path,
        "item_id": record["id"],
        "provider": record["provider"],
        "source": source.id,
        "source_name": source.name,
        "url": record["url"],
        "published_at": _published_at(record).isoformat(),
        "title_en": record["title_en"],
        "title": record["title_es"],
        "summary": record["summary_es"],
        "key_points": list(record.get("key_points") or ()),
        "services": list(record.get("services") or ()),
        "regions": [
            {"code": code, "name": region_labels().get(code, code)}
            for code in to_codes(record.get("regions") or ())
        ],
        "model_id": record["model_id"],
        "prompt_version": record["prompt_version"],
    }


def build_entries(
    records: Iterable[Mapping[str, Any]], sources: Iterable[Source]
) -> list[dict[str, Any]]:
    by_id = {source.id: source for source in sources}
    oldest_first = sorted(records, key=lambda record: (_published_at(record), record["id"]))
    taken: set[str] = set()
    entries = [_entry(record, _path(record, taken), by_id) for record in oldest_first]
    return entries[::-1]
