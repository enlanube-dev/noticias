import logging
import os
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, datetime, timedelta
from functools import cache
from typing import Any

import boto3
from boto3.dynamodb.types import TypeDeserializer

from noticias.models import Item, Status, Summary
from noticias.repo import KIND_NEWS, NewsRepository
from noticias.summarize import fidelity
from noticias.summarize.llm import (
    OPENROUTER,
    Summarizer,
    SummaryError,
    SummaryRefusedError,
    build_summarizer,
)

LOGGER = logging.getLogger(__name__)
LOGGER.setLevel(logging.INFO)
DESERIALIZER = TypeDeserializer()
SWEEP_ACTION = "sweep"
RECHECK_ACTION = "recheck"
DEFAULT_SWEEP_LIMIT = 50
MAX_SWEEP_LIMIT = 150
DEFAULT_SWEEP_MIN_AGE = timedelta(hours=1)

Clock = Callable[[], datetime]


class SweepError(RuntimeError):
    pass


def _utc_now() -> datetime:
    return datetime.now(UTC)


def deserialize(image: dict[str, Any]) -> dict[str, Any]:
    return {key: DESERIALIZER.deserialize(value) for key, value in image.items()}


def item_from_record(record: dict[str, Any]) -> Item:
    return Item(
        provider=record["provider"],
        source=record["source"],
        url=record["url"],
        published_at=datetime.fromisoformat(record["published_at"]),
        title_en=record["title_en"],
        source_text=record["source_text"],
        categories=tuple(record.get("categories") or ()),
    )


def summary_from_record(record: dict[str, Any]) -> Summary:
    return Summary(
        title_es=record["title_es"],
        summary_es=record["summary_es"],
        key_points=tuple(record.get("key_points") or ()),
        services=tuple(record.get("services") or ()),
        regions=tuple(record.get("regions") or ()),
    )


def _bounded(limit: int) -> int:
    return min(max(limit, 1), MAX_SWEEP_LIMIT)


def is_pending_news(record: dict[str, Any]) -> bool:
    return record.get("kind") == KIND_NEWS and record.get("status") == Status.PENDING.value


def process(
    record: dict[str, Any],
    repo: NewsRepository,
    summarizer: Summarizer,
    now: Clock = _utc_now,
) -> Status | None:
    current = repo.get(record["id"])
    if current is None or not is_pending_news(current):
        return None
    item = item_from_record(current)
    try:
        summary = summarizer.summarize(item)
    except SummaryRefusedError as error:
        summary, issues = None, [str(error)]
    except SummaryError as error:
        summary, issues = None, [f"respuesta inválida del modelo: {error}"]
    else:
        issues = fidelity.check(summary, item)
    status = Status.PUBLISHED if summary is not None and not issues else Status.NEEDS_REVIEW
    saved = repo.save_result(
        item.id,
        status=status,
        summary=summary,
        issues=issues,
        model_id=summarizer.model_id,
        prompt_version=summarizer.prompt_version,
        now=now(),
    )
    LOGGER.info(
        "resumen %s",
        item.id,
        extra={"status": status.value, "issues": issues, "saved": saved, "url": item.url},
    )
    return status if saved else None


def handle_records(
    records: Iterable[dict[str, Any]],
    repo: NewsRepository,
    summarizer: Summarizer,
    now: Clock = _utc_now,
) -> dict[str, list[dict[str, str]]]:
    for record in records:
        change = record.get("dynamodb") or {}
        image = deserialize(change.get("NewImage") or {})
        if record.get("eventName") != "INSERT" or not is_pending_news(image):
            continue
        try:
            process(image, repo, summarizer, now)
        except Exception:
            LOGGER.exception("falló el resumen de %s", image.get("id"))
            return {"batchItemFailures": [{"itemIdentifier": change["SequenceNumber"]}]}
    return {"batchItemFailures": []}


def sweep(
    repo: NewsRepository,
    summarizer: Summarizer,
    *,
    limit: int = DEFAULT_SWEEP_LIMIT,
    min_age: timedelta = DEFAULT_SWEEP_MIN_AGE,
    now: Clock = _utc_now,
) -> dict[str, int]:
    pending = repo.list_pending(now() - min_age, _bounded(limit))
    counts = {"pending": len(pending), "published": 0, "needs_review": 0, "skipped": 0, "failed": 0}
    for record in pending:
        try:
            status = process(record, repo, summarizer, now)
        except Exception:
            LOGGER.exception("falló el resumen de %s", record.get("id"))
            counts["failed"] += 1
            continue
        key = status.value.lower() if status else "skipped"
        counts[key] += 1
    LOGGER.info("barrido de pendientes", extra={"counts": counts})
    if counts["failed"]:
        raise SweepError(f"fallaron {counts['failed']} de {counts['pending']} pendientes")
    return counts


def recheck(
    repo: NewsRepository,
    *,
    limit: int = DEFAULT_SWEEP_LIMIT,
    now: Clock = _utc_now,
) -> dict[str, int]:
    flagged = repo.list_needs_review(_bounded(limit))
    counts = {"needs_review": len(flagged), "published": 0, "unchanged": 0, "skipped": 0}
    for record in flagged:
        issues = fidelity.check(summary_from_record(record), item_from_record(record))
        status = Status.NEEDS_REVIEW if issues else Status.PUBLISHED
        saved = repo.save_recheck(record["id"], status=status, issues=issues, now=now())
        if not saved:
            counts["skipped"] += 1
        elif status is Status.PUBLISHED:
            counts["published"] += 1
        else:
            counts["unchanged"] += 1
        LOGGER.info(
            "revalidación %s",
            record["id"],
            extra={"status": status.value, "issues": issues, "saved": saved},
        )
    LOGGER.info("revalidación de pendientes de revisión", extra={"counts": counts})
    return counts


@cache
def _repo(table_name: str) -> NewsRepository:
    return NewsRepository(boto3.resource("dynamodb").Table(table_name))


def read_parameter(name: str, client: Any = None) -> str:
    ssm = client or boto3.client("ssm")
    return ssm.get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]


def summarizer_from_env(env: Mapping[str, str], ssm: Any = None) -> Summarizer:
    provider = env.get("LLM_PROVIDER", OPENROUTER)
    api_key = None
    if provider == OPENROUTER:
        api_key = read_parameter(env["OPENROUTER_API_KEY_PARAMETER"], ssm)
    return build_summarizer(
        provider,
        region=env.get("AWS_REGION"),
        model_id=env.get("LLM_MODEL_ID") or None,
        api_key=api_key,
    )


@cache
def _summarizer() -> Summarizer:
    return summarizer_from_env(os.environ)


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    repo = _repo(os.environ["TABLE_NAME"])
    if event.get("action") == RECHECK_ACTION:
        return recheck(repo, limit=int(event.get("limit", DEFAULT_SWEEP_LIMIT)))
    summarizer = _summarizer()
    if event.get("action") == SWEEP_ACTION:
        return sweep(
            repo,
            summarizer,
            limit=int(event.get("limit", DEFAULT_SWEEP_LIMIT)),
            min_age=timedelta(minutes=int(event.get("min_age_minutes", 60))),
        )
    return handle_records(event.get("Records") or [], repo, summarizer)
