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
        self, condition: str, values: dict[str, Any], limit: int
    ) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        arguments: dict[str, Any] = {
            "FilterExpression": f"#kind = :news AND {condition}",
            "ExpressionAttributeNames": {"#kind": "kind", "#status": "status"},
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
            "#status = :review AND attribute_exists(title_es)",
            {":review": Status.NEEDS_REVIEW.value},
            limit,
        )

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
    ) -> bool:
        if status is Status.PUBLISHED:
            values["feed"] = FEED_INDEX_VALUE
        names = {f"#f{index}": name for index, name in enumerate(values)}
        placeholders = {f":v{index}": value for index, value in enumerate(values.values())}
        assignments = ", ".join(f"#f{index} = :v{index}" for index in range(len(values)))
        try:
            self._table.update_item(
                Key={"id": item_id},
                UpdateExpression=f"SET {assignments}",
                ConditionExpression="#status = :expected",
                ExpressionAttributeNames=names | {"#status": "status"},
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
