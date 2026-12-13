from typing import Any

from noticias.sources.rss import RssAdapter

PRODUCT_PREFIX = "general:products/"


class AwsWhatsNewAdapter(RssAdapter):
    def body(self, entry: Any) -> str:
        return entry.get("summary") or ""

    def categories(self, entry: Any) -> tuple[str, ...]:
        terms = (
            term.strip()
            for tag in entry.get("tags") or []
            for term in (tag.get("term") or "").split(",")
        )
        products = (
            term.removeprefix(PRODUCT_PREFIX) for term in terms if term.startswith(PRODUCT_PREFIX)
        )
        return tuple(dict.fromkeys(product for product in products if product))
