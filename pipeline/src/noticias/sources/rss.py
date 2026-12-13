from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import feedparser

from noticias.models import Item, Source, canonical_url
from noticias.text import html_to_text, truncate

MAX_SOURCE_CHARS = 12_000


class RssAdapter:
    def parse(self, source: Source, content: bytes) -> list[Item]:
        feed = feedparser.parse(content)
        items = (self.to_item(source, entry) for entry in feed.entries)
        return [item for item in items if item is not None]

    def to_item(self, source: Source, entry: Any) -> Item | None:
        link = (entry.get("link") or "").strip()
        title = html_to_text(entry.get("title") or "")
        published = self.published(entry)
        text = truncate(html_to_text(self.body(entry)), MAX_SOURCE_CHARS)
        if not self.same_host(source, link) or not title or not text or published is None:
            return None
        return Item(
            provider=source.provider,
            source=source.id,
            url=canonical_url(link),
            published_at=published,
            title_en=title,
            source_text=text,
            categories=self.categories(entry),
        )

    def same_host(self, source: Source, link: str) -> bool:
        if not link.startswith("https://"):
            return False
        try:
            host = urlsplit(link).hostname
        except ValueError:
            return False
        return host is not None and host == urlsplit(source.url).hostname

    def body(self, entry: Any) -> str:
        contents = entry.get("content") or []
        if contents and contents[0].get("value"):
            return contents[0]["value"]
        return entry.get("summary") or ""

    def categories(self, entry: Any) -> tuple[str, ...]:
        terms = ((tag.get("term") or "").strip() for tag in entry.get("tags") or [])
        return tuple(dict.fromkeys(term for term in terms if term))

    def published(self, entry: Any) -> datetime | None:
        for key in ("published_parsed", "updated_parsed"):
            value = entry.get(key)
            if value:
                return datetime(*value[:6], tzinfo=UTC)
        return None
