import logging
import os
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from functools import cache
from typing import Any

import boto3

from noticias.config import load_sources
from noticias.models import Source
from noticias.repo import NewsRepository
from noticias.sources import get_adapter
from noticias.sources.http import FeedState, FetchResult, fetch

LOGGER = logging.getLogger(__name__)
LOGGER.setLevel(logging.INFO)
DEFAULT_MAX_AGE_DAYS = 7
DEFAULT_SOURCES_FILE = "config/sources.yaml"

Fetcher = Callable[[str, FeedState], FetchResult]


class IngestError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class SourceReport:
    source: str
    not_modified: bool = False
    parsed: int = 0
    new: int = 0
    duplicated: int = 0
    too_old: int = 0
    error: str | None = None


def ingest_source(
    source: Source,
    repo: NewsRepository,
    fetcher: Fetcher,
    now: datetime,
    max_age: timedelta,
) -> SourceReport:
    result = fetcher(source.url, repo.get_feed_state(source.id))
    if result.not_modified or result.content is None:
        repo.save_feed_state(source.id, result.state, now)
        return SourceReport(source=source.id, not_modified=True)
    items = get_adapter(source.adapter).parse(source, result.content)
    oldest = now - max_age
    fresh = [item for item in items if item.published_at >= oldest]
    new = sum(repo.put_new(item, now) for item in fresh)
    repo.save_feed_state(source.id, result.state, now)
    return SourceReport(
        source=source.id,
        parsed=len(items),
        new=new,
        duplicated=len(fresh) - new,
        too_old=len(items) - len(fresh),
    )


def run(
    sources: Iterable[Source],
    repo: NewsRepository,
    *,
    fetcher: Fetcher = fetch,
    now: datetime | None = None,
    max_age: timedelta = timedelta(days=DEFAULT_MAX_AGE_DAYS),
) -> list[SourceReport]:
    moment = now or datetime.now(UTC)
    reports: list[SourceReport] = []
    for source in sources:
        try:
            report = ingest_source(source, repo, fetcher, moment, max_age)
        except Exception as error:
            LOGGER.exception("falló la ingesta de %s", source.id)
            report = SourceReport(source=source.id, error=f"{type(error).__name__}: {error}")
        LOGGER.info("ingesta %s", source.id, extra={"report": asdict(report)})
        reports.append(report)
    if reports and all(report.error for report in reports):
        raise IngestError("fallaron todas las fuentes")
    return reports


@cache
def _table(name: str) -> Any:
    return boto3.resource("dynamodb").Table(name)


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    sources = load_sources(os.environ.get("SOURCES_FILE", DEFAULT_SOURCES_FILE))
    repo = NewsRepository(_table(os.environ["TABLE_NAME"]))
    max_age = timedelta(days=int(os.environ.get("MAX_AGE_DAYS", DEFAULT_MAX_AGE_DAYS)))
    reports = run(sources, repo, max_age=max_age)
    return {"sources": [asdict(report) for report in reports]}
