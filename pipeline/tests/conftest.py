from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import boto3
import pytest
from moto import mock_aws

from noticias.models import Item, Source
from noticias.repo import NewsRepository

FIXTURES = Path(__file__).parent / "fixtures"
TABLE_NAME = "noticias-test"
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)

WHATS_NEW = Source(
    id="aws-whats-new",
    name="AWS What's New",
    provider="aws",
    adapter="aws_whats_new",
    url="https://aws.amazon.com/about-aws/whats-new/recent/feed/",
)
NEWS_BLOG = Source(
    id="aws-news-blog",
    name="AWS News Blog",
    provider="aws",
    adapter="rss",
    url="https://aws.amazon.com/blogs/aws/feed/",
)


def feed_bytes(name: str) -> bytes:
    return (FIXTURES / "feeds" / name).read_bytes()


@pytest.fixture
def rds_item() -> Item:
    return Item(
        provider="aws",
        source="aws-whats-new",
        url="https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-rds-additional-storage-volumes-cross-region-automated-backup/",
        published_at=datetime(2026, 12, 11, 15, 58, tzinfo=UTC),
        title_en=(
            "Amazon RDS for SQL Server and Oracle now support cross-Region automated backups "
            "on additional storage volumes"
        ),
        source_text=(
            "Amazon RDS for SQL Server and Amazon RDS for Oracle now support cross-Region "
            "automated backups for DB instances that use additional storage volumes.\n"
            "Additional storage volumes allow you to add up to three additional volumes to "
            "increase your storage capacity up to 256 TiB. RDS then copies your automated "
            "snapshots and transaction logs to the target Region.\n"
            "This feature is available in all commercial AWS Regions and the AWS GovCloud (US) "
            "Regions, including us-east-1 and eu-west-1, with 99.95% availability."
        ),
        categories=("amazon-rds",),
    )


@pytest.fixture
def aws_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.delenv("AWS_PROFILE", raising=False)


@pytest.fixture
def table(aws_env: None) -> Iterator[Any]:
    with mock_aws():
        resource = boto3.resource("dynamodb", region_name="us-east-1")
        created = resource.create_table(
            TableName=TABLE_NAME,
            BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "id", "AttributeType": "S"},
                {"AttributeName": "feed", "AttributeType": "S"},
                {"AttributeName": "published_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "by_date",
                    "KeySchema": [
                        {"AttributeName": "feed", "KeyType": "HASH"},
                        {"AttributeName": "published_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        )
        yield created


@pytest.fixture
def repo(table: Any) -> NewsRepository:
    return NewsRepository(table)
