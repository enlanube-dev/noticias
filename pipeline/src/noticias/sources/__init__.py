from typing import Protocol

from noticias.models import Item, Source
from noticias.sources.aws_whats_new import AwsWhatsNewAdapter
from noticias.sources.rss import RssAdapter


class Adapter(Protocol):
    def parse(self, source: Source, content: bytes) -> list[Item]: ...


ADAPTERS: dict[str, Adapter] = {
    "rss": RssAdapter(),
    "aws_whats_new": AwsWhatsNewAdapter(),
}


def get_adapter(name: str) -> Adapter:
    return ADAPTERS[name]
