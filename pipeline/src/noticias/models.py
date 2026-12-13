import hashlib
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = frozenset(
    {
        "sc_campaign",
        "sc_category",
        "sc_channel",
        "sc_content",
        "sc_country",
        "sc_detail",
        "sc_geo",
        "sc_medium",
        "sc_outcome",
        "sc_publisher",
        "trk",
        "trkcampaign",
    }
)


class Status(StrEnum):
    PENDING = "PENDING"
    PUBLISHED = "PUBLISHED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


@dataclass(frozen=True, slots=True)
class Source:
    id: str
    name: str
    provider: str
    adapter: str
    url: str


@dataclass(frozen=True, slots=True)
class Item:
    provider: str
    source: str
    url: str
    published_at: datetime
    title_en: str
    source_text: str
    categories: tuple[str, ...] = ()

    @property
    def id(self) -> str:
        return item_id(self.url)


@dataclass(frozen=True, slots=True)
class Summary:
    title_es: str
    summary_es: str
    key_points: tuple[str, ...]
    services: tuple[str, ...]
    regions: tuple[str, ...]


def _is_tracking(key: str) -> bool:
    lowered = key.lower()
    return lowered.startswith("utm_") or lowered in TRACKING_PARAMS


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if parts.port and parts.port != 443:
        host = f"{host}:{parts.port}"
    query = sorted(
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not _is_tracking(key)
    )
    return urlunsplit(("https", host, parts.path or "/", urlencode(query), ""))


def item_id(url: str) -> str:
    return hashlib.sha256(canonical_url(url).encode("utf-8")).hexdigest()
