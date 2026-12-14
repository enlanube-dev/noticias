from datetime import datetime
from typing import Any

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from noticias.models import Item, Status, Summary
from noticias.sources.http import FeedState

FEED_INDEX_VALUE = "ALL"
INDEX_BY_DATE = "by_date"
META_LAST_CHANGE = "META#last_change"
SOURCE_PREFIX = "SOURCE#"
KIND_NEWS = "news"
KIND_SOURCE = "source"
KIND_META = "meta"
CONDITION_FAILED = "ConditionalCheckFailedException"
SUMMARY_FIELDS = ("title_es", "summary_es", "key_points", "services", "regions")
REVIEW_FIELDS = ("fidelity_issues", "review", "reviewed_at", "discarded_at")


def _condition_failed(error: ClientError) -> bool:
    return error.response.get("Error", {}).get("Code") == CONDITION_FAILED


class NewsRepository:
    def __init__(self, table: Any) -> None:
        self._table = table

    def put_new(self, item: Item, now: datetime) -> bool:
        record = {
            "id": item.id,
            "kind": KIND_NEWS,
            "provider": item.provider,
            "source": item.source,
            "url": item.url,
            "published_at": item.published_at.isoformat(),
            "title_en": item.title_en,
            "source_text": item.source_text,
            "categories": list(item.categories),
            "status": Status.PENDING.value,
            "created_at": now.isoformat(),
        }
        try:
            self._table.put_item(Item=record, ConditionExpression="attribute_not_exists(id)")
        except ClientError as error:
            if _condition_failed(error):
                return False
            raise
        return True

    def get(self, item_id: str) -> dict[str, Any] | None:
        return self._table.get_item(Key={"id": item_id}).get("Item")

    def _scan_news(
        self,
        condition: str,
        values: dict[str, Any],
        limit: int,
        names: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        arguments: dict[str, Any] = {
            "FilterExpression": f"#kind = :news AND {condition}",
            "ExpressionAttributeNames": {"#kind": "kind", **(names or {"#status": "status"})},
            "ExpressionAttributeValues": {":news": KIND_NEWS, **values},
        }
        while len(found) < limit:
            page = self._table.scan(**arguments)
            found += page.get("Items", [])
            if "LastEvaluatedKey" not in page:
                break
            arguments["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        found.sort(key=lambda record: record["created_at"])
        return found[:limit]

    def list_published(self) -> list[dict[str, Any]]:
        published: list[dict[str, Any]] = []
        arguments: dict[str, Any] = {
            "IndexName": INDEX_BY_DATE,
            "KeyConditionExpression": Key("feed").eq(FEED_INDEX_VALUE),
            "ScanIndexForward": False,
        }
        while True:
            page = self._table.query(**arguments)
            published += page.get("Items", [])
            if "LastEvaluatedKey" not in page:
                return published
            arguments["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def list_pending(self, created_before: datetime, limit: int) -> list[dict[str, Any]]:
        return self._scan_news(
            "#status = :pending AND created_at < :cutoff",
            {":pending": Status.PENDING.value, ":cutoff": created_before.isoformat()},
            limit,
        )

    def list_needs_review(self, limit: int) -> list[dict[str, Any]]:
        return self._scan_news(
            "#status = :review AND attribute_exists(title_es) "
            "AND attribute_not_exists(discarded_at)",
            {":review": Status.NEEDS_REVIEW.value},
            limit,
        )

    def list_review_queue(self, limit: int, *, discarded: bool = False) -> list[dict[str, Any]]:
        condition = "#status = :review"
        if not discarded:
            condition += " AND attribute_not_exists(discarded_at)"
        return self._scan_news(condition, {":review": Status.NEEDS_REVIEW.value}, limit)

    def find_by_prefix(self, prefix: str, limit: int = 2) -> list[dict[str, Any]]:
        return self._scan_news(
            "begins_with(#id, :prefix)", {":prefix": prefix}, limit, names={"#id": "id"}
        )

    def approve(self, item_id: str, now: datetime) -> bool:
        values: dict[str, Any] = {
            "status": Status.PUBLISHED.value,
            "review": "approved",
            "reviewed_at": now.isoformat(),
        }
        return self._update_status(
            item_id,
            values,
            Status.PUBLISHED,
            Status.NEEDS_REVIEW,
            now,
            condition="attribute_exists(title_es)",
            remove=("discarded_at",),
        )

    def discard(self, item_id: str, now: datetime) -> bool:
        values: dict[str, Any] = {
            "review": "discarded",
            "reviewed_at": now.isoformat(),
            "discarded_at": now.isoformat(),
        }
        return self._update_status(item_id, values, Status.NEEDS_REVIEW, Status.NEEDS_REVIEW, now)

    def requeue(self, item_id: str, now: datetime) -> bool:
        removed = ("feed", *SUMMARY_FIELDS, *REVIEW_FIELDS)
        names = {f"#r{index}": name for index, name in enumerate(removed)}
        try:
            response = self._table.update_item(
                Key={"id": item_id},
                UpdateExpression=(
                    "SET #status = :pending, requeued_at = :now REMOVE " + ", ".join(names)
                ),
                ConditionExpression="#status IN (:review, :published)",
                ExpressionAttributeNames=names | {"#status": "status"},
                ExpressionAttributeValues={
                    ":pending": Status.PENDING.value,
                    ":now": now.isoformat(),
                    ":review": Status.NEEDS_REVIEW.value,
                    ":published": Status.PUBLISHED.value,
                },
                ReturnValues="ALL_OLD",
            )
        except ClientError as error:
            if _condition_failed(error):
                return False
            raise
        if "feed" in response.get("Attributes", {}):
            self.touch_last_change(now)
        return True

    def get_feed_state(self, source_id: str) -> FeedState:
        record = self.get(SOURCE_PREFIX + source_id) or {}
        return FeedState(etag=record.get("etag"), last_modified=record.get("last_modified"))

    def save_feed_state(self, source_id: str, state: FeedState, now: datetime) -> None:
        record = {
            "id": SOURCE_PREFIX + source_id,
            "kind": KIND_SOURCE,
            "checked_at": now.isoformat(),
        }
        if state.etag:
            record["etag"] = state.etag
        if state.last_modified:
            record["last_modified"] = state.last_modified
        self._table.put_item(Item=record)

    def save_result(
        self,
        item_id: str,
        *,
        status: Status,
        summary: Summary | None,
        issues: list[str],
        model_id: str,
        prompt_version: str,
        now: datetime,
    ) -> bool:
        values: dict[str, Any] = {
            "status": status.value,
            "fidelity_issues": issues,
            "model_id": model_id,
            "prompt_version": prompt_version,
            "summarized_at": now.isoformat(),
        }
        if summary is not None:
            values |= {
                "title_es": summary.title_es,
                "summary_es": summary.summary_es,
                "key_points": list(summary.key_points),
                "services": list(summary.services),
                "regions": list(summary.regions),
            }
        return self._update_status(item_id, values, status, Status.PENDING, now)

    def save_recheck(
        self, item_id: str, *, status: Status, issues: list[str], now: datetime
    ) -> bool:
        values: dict[str, Any] = {
            "status": status.value,
            "fidelity_issues": issues,
            "rechecked_at": now.isoformat(),
        }
        return self._update_status(item_id, values, status, Status.NEEDS_REVIEW, now)

    def _update_status(
        self,
        item_id: str,
        values: dict[str, Any],
        status: Status,
        expected: Status,
        now: datetime,
        *,
        condition: str | None = None,
        remove: tuple[str, ...] = (),
    ) -> bool:
        if status is Status.PUBLISHED:
            values["feed"] = FEED_INDEX_VALUE
        names = {f"#f{index}": name for index, name in enumerate(values)}
        placeholders = {f":v{index}": value for index, value in enumerate(values.values())}
        assignments = ", ".join(f"#f{index} = :v{index}" for index in range(len(values)))
        expression = f"SET {assignments}"
        removed = {f"#r{index}": name for index, name in enumerate(remove)}
        if removed:
            expression += " REMOVE " + ", ".join(removed)
        check = "#status = :expected"
        if condition:
            check += f" AND {condition}"
        try:
            self._table.update_item(
                Key={"id": item_id},
                UpdateExpression=expression,
                ConditionExpression=check,
                ExpressionAttributeNames=names | removed | {"#status": "status"},
                ExpressionAttributeValues=placeholders | {":expected": expected.value},
            )
        except ClientError as error:
            if _condition_failed(error):
                return False
            raise
        if status is Status.PUBLISHED:
            self.touch_last_change(now)
        return True

    def touch_last_change(self, now: datetime) -> None:
        self._table.put_item(
            Item={"id": META_LAST_CHANGE, "kind": KIND_META, "changed_at": now.isoformat()}
        )
