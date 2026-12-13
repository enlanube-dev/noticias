from dataclasses import replace
from datetime import timedelta
from typing import Any

from boto3.dynamodb.conditions import Key

from noticias.models import Item, Status, Summary
from noticias.repo import META_LAST_CHANGE, NewsRepository
from noticias.sources.http import FeedState

from conftest import NOW

SUMMARY = Summary(
    title_es="Amazon RDS admite backups automatizados entre regiones",
    summary_es="Amazon RDS for SQL Server y Amazon RDS for Oracle admiten backups.",
    key_points=("Hasta 256 TiB.",),
    services=("Amazon RDS for SQL Server",),
    regions=(),
)


def test_put_new_deduplicates(repo: NewsRepository, rds_item: Item) -> None:
    assert repo.put_new(rds_item, NOW) is True
    assert repo.put_new(rds_item, NOW + timedelta(hours=1)) is False
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.PENDING.value
    assert stored["kind"] == "news"
    assert stored["created_at"] == NOW.isoformat()
    assert "feed" not in stored


def test_feed_state_roundtrip(repo: NewsRepository) -> None:
    assert repo.get_feed_state("aws-whats-new") == FeedState()
    state = FeedState(etag=None, last_modified="Sat, 12 Dec 2026 23:03:01 GMT")
    repo.save_feed_state("aws-whats-new", state, NOW)
    assert repo.get_feed_state("aws-whats-new") == state


def by_date(table: Any) -> list[dict[str, Any]]:
    return table.query(IndexName="by_date", KeyConditionExpression=Key("feed").eq("ALL"))["Items"]


def test_publish_sets_feed_and_last_change(
    repo: NewsRepository, table: Any, rds_item: Item
) -> None:
    repo.put_new(rds_item, NOW)
    saved = repo.save_result(
        rds_item.id,
        status=Status.PUBLISHED,
        summary=SUMMARY,
        issues=[],
        model_id="anthropic.claude-haiku-5-5",
        prompt_version="v1",
        now=NOW,
    )
    assert saved is True
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.PUBLISHED.value
    assert stored["title_es"] == SUMMARY.title_es
    assert stored["key_points"] == ["Hasta 256 TiB."]
    assert stored["model_id"] == "anthropic.claude-haiku-5-5"
    assert [record["id"] for record in by_date(table)] == [rds_item.id]
    meta = repo.get(META_LAST_CHANGE)
    assert meta is not None
    assert meta["changed_at"] == NOW.isoformat()


def test_needs_review_is_not_indexed(repo: NewsRepository, table: Any, rds_item: Item) -> None:
    repo.put_new(rds_item, NOW)
    repo.save_result(
        rds_item.id,
        status=Status.NEEDS_REVIEW,
        summary=None,
        issues=["el modelo rechazó la solicitud"],
        model_id="m",
        prompt_version="v1",
        now=NOW,
    )
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.NEEDS_REVIEW.value
    assert stored["fidelity_issues"] == ["el modelo rechazó la solicitud"]
    assert "title_es" not in stored
    assert by_date(table) == []
    assert repo.get(META_LAST_CHANGE) is None


def test_save_result_only_once(repo: NewsRepository, rds_item: Item) -> None:
    repo.put_new(rds_item, NOW)
    arguments: dict[str, Any] = {
        "status": Status.PUBLISHED,
        "summary": SUMMARY,
        "issues": [],
        "model_id": "m",
        "prompt_version": "v1",
        "now": NOW,
    }
    assert repo.save_result(rds_item.id, **arguments) is True
    assert repo.save_result(rds_item.id, **arguments) is False


def test_list_published_is_newest_first(repo: NewsRepository, rds_item: Item) -> None:
    older = replace(
        rds_item,
        url="https://aws.amazon.com/about-aws/whats-new/2026/12/older/",
        published_at=rds_item.published_at - timedelta(days=2),
    )
    hidden = replace(rds_item, url="https://aws.amazon.com/about-aws/whats-new/2026/12/hidden/")
    for item, status in (
        (older, Status.PUBLISHED),
        (rds_item, Status.PUBLISHED),
        (hidden, Status.NEEDS_REVIEW),
    ):
        repo.put_new(item, NOW)
        repo.save_result(
            item.id,
            status=status,
            summary=SUMMARY,
            issues=[],
            model_id="m",
            prompt_version="v3",
            now=NOW,
        )
    assert [record["id"] for record in repo.list_published()] == [rds_item.id, older.id]
