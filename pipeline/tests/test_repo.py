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


def save(repo: NewsRepository, item: Item, status: Status, summary: Summary | None) -> None:
    repo.put_new(item, NOW)
    repo.save_result(
        item.id,
        status=status,
        summary=summary,
        issues=["cifra que no está en la fuente: 5"] if status is Status.NEEDS_REVIEW else [],
        model_id="m",
        prompt_version="v3",
        now=NOW,
    )


def test_approve_publishes_a_reviewed_summary(
    repo: NewsRepository, table: Any, rds_item: Item
) -> None:
    save(repo, rds_item, Status.NEEDS_REVIEW, SUMMARY)
    later = NOW + timedelta(hours=1)
    assert repo.approve(rds_item.id, later) is True
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.PUBLISHED.value
    assert stored["review"] == "approved"
    assert stored["fidelity_issues"] == ["cifra que no está en la fuente: 5"]
    assert [record["id"] for record in by_date(table)] == [rds_item.id]
    meta = repo.get(META_LAST_CHANGE)
    assert meta is not None
    assert meta["changed_at"] == later.isoformat()
    assert repo.approve(rds_item.id, later) is False


def test_approve_needs_a_summary(repo: NewsRepository, table: Any, rds_item: Item) -> None:
    save(repo, rds_item, Status.NEEDS_REVIEW, None)
    assert repo.approve(rds_item.id, NOW) is False
    assert by_date(table) == []


def test_discard_hides_from_queue_and_recheck(repo: NewsRepository, rds_item: Item) -> None:
    other = replace(rds_item, url="https://aws.amazon.com/about-aws/whats-new/2026/12/other/")
    save(repo, rds_item, Status.NEEDS_REVIEW, SUMMARY)
    save(repo, other, Status.NEEDS_REVIEW, None)
    assert repo.discard(rds_item.id, NOW) is True
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.NEEDS_REVIEW.value
    assert stored["review"] == "discarded"
    assert [record["id"] for record in repo.list_review_queue(10)] == [other.id]
    assert {record["id"] for record in repo.list_review_queue(10, discarded=True)} == {
        rds_item.id,
        other.id,
    }
    assert repo.list_needs_review(10) == []
    assert repo.approve(rds_item.id, NOW) is True
    approved = repo.get(rds_item.id)
    assert approved is not None
    assert "discarded_at" not in approved


def test_requeue_clears_summary_and_unpublishes(
    repo: NewsRepository, table: Any, rds_item: Item
) -> None:
    save(repo, rds_item, Status.PUBLISHED, SUMMARY)
    later = NOW + timedelta(hours=2)
    assert repo.requeue(rds_item.id, later) is True
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.PENDING.value
    assert stored["requeued_at"] == later.isoformat()
    for field in ("feed", "title_es", "summary_es", "key_points", "fidelity_issues"):
        assert field not in stored
    assert stored["source_text"] == rds_item.source_text
    assert by_date(table) == []
    meta = repo.get(META_LAST_CHANGE)
    assert meta is not None
    assert meta["changed_at"] == later.isoformat()
    assert [record["id"] for record in repo.list_pending(later, 10)] == [rds_item.id]
    assert repo.requeue(rds_item.id, later) is False


def test_requeue_from_review_does_not_touch_last_change(
    repo: NewsRepository, rds_item: Item
) -> None:
    save(repo, rds_item, Status.NEEDS_REVIEW, SUMMARY)
    assert repo.requeue(rds_item.id, NOW) is True
    assert repo.get(META_LAST_CHANGE) is None


def test_find_by_prefix(repo: NewsRepository, rds_item: Item) -> None:
    save(repo, rds_item, Status.PUBLISHED, SUMMARY)
    repo.save_feed_state("aws-whats-new", FeedState(etag="x"), NOW)
    assert [record["id"] for record in repo.find_by_prefix(rds_item.id[:8])] == [rds_item.id]
    assert repo.find_by_prefix("SOURCE#") == []
