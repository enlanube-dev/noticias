from collections.abc import Callable
from datetime import timedelta
from typing import Any

import boto3
import pytest
from boto3.dynamodb.types import TypeSerializer
from moto import mock_aws

from noticias.handlers import ingest, summarize
from noticias.models import Item, Status, Summary, item_id
from noticias.repo import NewsRepository
from noticias.sources.http import FeedState, FetchResult
from noticias.summarize.llm import SummaryError, SummaryRefusedError

from conftest import NEWS_BLOG, NOW, WHATS_NEW, feed_bytes
from fakes import StaticSummarizer

MONTH = timedelta(days=30)
FEEDS = {
    WHATS_NEW.url: "aws-whats-new.xml",
    NEWS_BLOG.url: "aws-news-blog.xml",
}


def fixture_fetcher(states: list[FeedState]) -> Callable[[str, FeedState], FetchResult]:
    def fetcher(url: str, state: FeedState) -> FetchResult:
        states.append(state)
        return FetchResult(content=feed_bytes(FEEDS[url]), state=FeedState(last_modified="v1"))

    return fetcher


def test_ingest_stores_new_items_once(repo: NewsRepository) -> None:
    states: list[FeedState] = []
    fetcher = fixture_fetcher(states)
    first = ingest.run([WHATS_NEW, NEWS_BLOG], repo, fetcher=fetcher, now=NOW, max_age=MONTH)
    assert [(report.source, report.new, report.too_old) for report in first] == [
        ("aws-whats-new", 3, 0),
        ("aws-news-blog", 2, 0),
    ]
    second = ingest.run([WHATS_NEW, NEWS_BLOG], repo, fetcher=fetcher, now=NOW, max_age=MONTH)
    assert [report.new for report in second] == [0, 0]
    assert [report.duplicated for report in second] == [3, 2]
    assert states[2:] == [FeedState(last_modified="v1"), FeedState(last_modified="v1")]


def test_ingest_skips_old_items(repo: NewsRepository) -> None:
    reports = ingest.run(
        [NEWS_BLOG], repo, fetcher=fixture_fetcher([]), now=NOW, max_age=timedelta(days=1)
    )
    assert reports[0].new == 0
    assert reports[0].too_old == 2


def test_ingest_not_modified(repo: NewsRepository) -> None:
    def fetcher(url: str, state: FeedState) -> FetchResult:
        return FetchResult(content=None, state=state)

    reports = ingest.run([WHATS_NEW], repo, fetcher=fetcher, now=NOW)
    assert reports[0].not_modified


def test_ingest_isolates_failures(repo: NewsRepository) -> None:
    def fetcher(url: str, state: FeedState) -> FetchResult:
        if url == WHATS_NEW.url:
            raise TimeoutError("lento")
        return FetchResult(content=feed_bytes(FEEDS[url]), state=FeedState())

    reports = ingest.run([WHATS_NEW, NEWS_BLOG], repo, fetcher=fetcher, now=NOW, max_age=MONTH)
    assert reports[0].error == "TimeoutError: lento"
    assert reports[1].new == 2
    assert repo.get_feed_state(WHATS_NEW.id) == FeedState()


def test_ingest_raises_when_everything_fails(repo: NewsRepository) -> None:
    def fetcher(url: str, state: FeedState) -> FetchResult:
        raise ConnectionError("sin red")

    with pytest.raises(ingest.IngestError):
        ingest.run([WHATS_NEW, NEWS_BLOG], repo, fetcher=fetcher, now=NOW)


def rss_feed(entries: list[tuple[str, str]]) -> bytes:
    items = "".join(
        f"<item><title>{slug}</title><link>https://aws.amazon.com/blogs/aws/{slug}/</link>"
        f"<description>texto</description><pubDate>{date}</pubDate></item>"
        for slug, date in entries
    )
    return (
        f'<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>{items}</channel></rss>'
    ).encode()


def static_fetcher(content: bytes) -> Callable[[str, FeedState], FetchResult]:
    return lambda url, state: FetchResult(content=content, state=FeedState())


def test_ingest_caps_new_items_per_source(repo: NewsRepository) -> None:
    feed = rss_feed(
        [(f"n-{hour:02d}", f"Sat, 12 Dec 2026 {hour:02d}:00:00 GMT") for hour in range(6)]
    )
    fetcher = static_fetcher(feed)
    first = ingest.run([NEWS_BLOG], repo, fetcher=fetcher, now=NOW, max_new=4)
    assert (first[0].new, first[0].capped, first[0].duplicated) == (4, 2, 0)
    assert repo.get(blog_id("n-05")) is not None
    assert repo.get(blog_id("n-00")) is None
    second = ingest.run([NEWS_BLOG], repo, fetcher=fetcher, now=NOW, max_new=4)
    assert (second[0].new, second[0].capped, second[0].duplicated) == (2, 0, 4)


def test_ingest_skips_future_items(repo: NewsRepository) -> None:
    feed = rss_feed(
        [
            ("ahora", "Sat, 12 Dec 2026 12:30:00 GMT"),
            ("futuro", "Sun, 31 Dec 2028 00:00:00 GMT"),
            ("viejo", "Sat, 01 Jan 2000 00:00:00 GMT"),
        ]
    )
    reports = ingest.run([NEWS_BLOG], repo, fetcher=static_fetcher(feed), now=NOW, max_age=MONTH)
    assert (reports[0].new, reports[0].future, reports[0].too_old) == (1, 1, 1)
    assert repo.get(blog_id("futuro")) is None


def blog_id(slug: str) -> str:
    return item_id(f"https://aws.amazon.com/blogs/aws/{slug}/")


SERIALIZER = TypeSerializer()


def stream_record(repo: NewsRepository, item: Item, sequence: str) -> dict[str, Any]:
    stored = repo.get(item.id)
    assert stored is not None
    return {
        "eventName": "INSERT",
        "dynamodb": {
            "SequenceNumber": sequence,
            "NewImage": {key: SERIALIZER.serialize(value) for key, value in stored.items()},
        },
    }


GOOD = Summary(
    title_es="Amazon RDS for SQL Server admite backups entre regiones",
    summary_es="Amazon RDS for SQL Server admite backups automatizados entre regiones.",
    key_points=("Hasta 256 TiB de capacidad.",),
    services=("Amazon RDS for SQL Server",),
    regions=(),
)


def test_summarize_publishes_clean_summary(repo: NewsRepository, rds_item: Item) -> None:
    repo.put_new(rds_item, NOW)
    summarizer = StaticSummarizer(GOOD)
    result = summarize.handle_records(
        [stream_record(repo, rds_item, "1")], repo, summarizer, lambda: NOW
    )
    assert result == {"batchItemFailures": []}
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.PUBLISHED.value
    assert stored["feed"] == "ALL"
    assert stored["model_id"] == "fake-model"
    assert summarizer.calls[0].url == rds_item.url


def test_summarize_flags_invented_facts(repo: NewsRepository, rds_item: Item) -> None:
    repo.put_new(rds_item, NOW)
    invented = Summary(
        title_es=GOOD.title_es,
        summary_es=GOOD.summary_es,
        key_points=("Disponible en ap-south-2 desde hoy.",),
        services=(),
        regions=(),
    )
    summarize.handle_records(
        [stream_record(repo, rds_item, "1")], repo, StaticSummarizer(invented), lambda: NOW
    )
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.NEEDS_REVIEW.value
    assert "región que no está en la fuente: ap-south-2" in stored["fidelity_issues"]
    assert "feed" not in stored


@pytest.mark.parametrize(
    ("error", "issue"),
    [
        (SummaryRefusedError("el modelo rechazó la solicitud"), "el modelo rechazó la solicitud"),
        (SummaryError("respuesta incompleta: max_tokens"), "respuesta inválida del modelo"),
    ],
)
def test_summarize_model_errors_go_to_review(
    repo: NewsRepository, rds_item: Item, error: Exception, issue: str
) -> None:
    repo.put_new(rds_item, NOW)
    summarize.handle_records(
        [stream_record(repo, rds_item, "1")], repo, StaticSummarizer(error), lambda: NOW
    )
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.NEEDS_REVIEW.value
    assert stored["fidelity_issues"][0].startswith(issue)


def test_summarize_reports_first_failure(repo: NewsRepository, rds_item: Item) -> None:
    repo.put_new(rds_item, NOW)
    record = stream_record(repo, rds_item, "7")
    summarizer = StaticSummarizer(RuntimeError("throttled"))
    result = summarize.handle_records([record, record], repo, summarizer, lambda: NOW)
    assert result == {"batchItemFailures": [{"itemIdentifier": "7"}]}
    assert len(summarizer.calls) == 1
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.PENDING.value


def test_summarize_skips_processed_and_foreign_records(
    repo: NewsRepository, rds_item: Item
) -> None:
    repo.put_new(rds_item, NOW)
    record = stream_record(repo, rds_item, "1")
    summarizer = StaticSummarizer(GOOD)
    summarize.handle_records([record], repo, summarizer, lambda: NOW)
    summarize.handle_records([record], repo, summarizer, lambda: NOW)
    meta = {
        "eventName": "INSERT",
        "dynamodb": {
            "SequenceNumber": "2",
            "NewImage": {"id": {"S": "META#last_change"}, "kind": {"S": "meta"}},
        },
    }
    modify = {**record, "eventName": "MODIFY"}
    summarize.handle_records([meta, modify], repo, summarizer, lambda: NOW)
    assert len(summarizer.calls) == 1


def test_sweep_processes_old_pending_items(repo: NewsRepository, rds_item: Item) -> None:
    repo.put_new(rds_item, NOW - timedelta(hours=3))
    fresh = Item(
        provider="aws",
        source="aws-whats-new",
        url="https://aws.amazon.com/about-aws/whats-new/2026/12/fresh/",
        published_at=NOW,
        title_en="Fresh",
        source_text="Fresh news.",
    )
    repo.put_new(fresh, NOW)
    summarizer = StaticSummarizer(GOOD)
    counts = summarize.sweep(repo, summarizer, now=lambda: NOW)
    assert counts == {
        "pending": 1,
        "published": 1,
        "needs_review": 0,
        "skipped": 0,
        "failed": 0,
    }
    assert [item.url for item in summarizer.calls] == [rds_item.url]
    stored = repo.get(fresh.id)
    assert stored is not None
    assert stored["status"] == Status.PENDING.value


def test_sweep_reports_failures(repo: NewsRepository, rds_item: Item) -> None:
    repo.put_new(rds_item, NOW - timedelta(hours=3))
    with pytest.raises(summarize.SweepError, match="fallaron 1 de 1"):
        summarize.sweep(repo, StaticSummarizer(RuntimeError("throttled")), now=lambda: NOW)


def test_sweep_respects_limit(repo: NewsRepository, rds_item: Item) -> None:
    for index in range(3):
        url = f"https://aws.amazon.com/about-aws/whats-new/2026/12/item-{index}/"
        repo.put_new(
            Item(
                provider="aws",
                source="aws-whats-new",
                url=url,
                published_at=NOW,
                title_en=rds_item.title_en,
                source_text=rds_item.source_text,
            ),
            NOW - timedelta(hours=index + 2),
        )
    summarizer = StaticSummarizer(GOOD)
    counts = summarize.sweep(repo, summarizer, limit=2, now=lambda: NOW)
    assert counts["pending"] == 2
    assert [item.url.rsplit("-", 1)[1] for item in summarizer.calls] == ["2/", "1/"]


def flag(repo: NewsRepository, item: Item, summary: Summary | None, issues: list[str]) -> None:
    repo.put_new(item, NOW)
    repo.save_result(
        item.id,
        status=Status.NEEDS_REVIEW,
        summary=summary,
        issues=issues,
        model_id="fake-model",
        prompt_version="v2",
        now=NOW,
    )


def test_recheck_publishes_false_positives(repo: NewsRepository, rds_item: Item) -> None:
    flag(repo, rds_item, GOOD, ["región listada que no está en la fuente: us-east-1"])
    counts = summarize.recheck(repo, now=lambda: NOW)
    assert counts == {"needs_review": 1, "published": 1, "unchanged": 0, "skipped": 0}
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.PUBLISHED.value
    assert stored["fidelity_issues"] == []
    assert stored["feed"] == "ALL"
    assert stored["prompt_version"] == "v2"
    assert repo.get("META#last_change") is not None


def test_recheck_keeps_real_issues_and_skips_missing_summaries(
    repo: NewsRepository, rds_item: Item
) -> None:
    invented = Summary(
        title_es=GOOD.title_es,
        summary_es=GOOD.summary_es,
        key_points=("Disponible en ap-south-2 desde hoy.",),
        services=(),
        regions=(),
    )
    flag(repo, rds_item, invented, ["antiguo"])
    refused = Item(
        provider="aws",
        source="aws-whats-new",
        url="https://aws.amazon.com/about-aws/whats-new/2026/12/refused/",
        published_at=NOW,
        title_en="Refused",
        source_text="Refused news.",
    )
    flag(repo, refused, None, ["el modelo rechazó la solicitud"])
    counts = summarize.recheck(repo, now=lambda: NOW)
    assert counts == {"needs_review": 1, "published": 0, "unchanged": 1, "skipped": 0}
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.NEEDS_REVIEW.value
    assert stored["fidelity_issues"] == ["región que no está en la fuente: ap-south-2"]
    assert "feed" not in stored


def test_handler_recheck_does_not_build_summarizer(
    repo: NewsRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> None:
        raise AssertionError("no debe leer la key ni crear el cliente")

    monkeypatch.setattr(summarize, "_repo", lambda _: repo)
    monkeypatch.setattr(summarize, "_summarizer", fail)
    monkeypatch.setenv("TABLE_NAME", "noticias")
    result = summarize.handler({"action": "recheck"}, None)
    assert result == {"needs_review": 0, "published": 0, "unchanged": 0, "skipped": 0}


def test_summarizer_from_env_reads_key_from_ssm(aws_env: None) -> None:
    with mock_aws():
        ssm = boto3.client("ssm", region_name="us-east-1")
        ssm.put_parameter(
            Name="/noticias/openrouter-api-key", Value="or-secret", Type="SecureString"
        )
        summarizer = summarize.summarizer_from_env(
            {
                "OPENROUTER_API_KEY_PARAMETER": "/noticias/openrouter-api-key",
            },
            ssm,
        )
    assert summarizer.model_id == "anthropic/claude-haiku-5.5"
    assert summarizer._client.auth_token == "or-secret"


def test_summarizer_from_env_uses_model_override(aws_env: None) -> None:
    with mock_aws():
        ssm = boto3.client("ssm", region_name="us-east-1")
        ssm.put_parameter(
            Name="/noticias/openrouter-api-key", Value="or-secret", Type="SecureString"
        )
        summarizer = summarize.summarizer_from_env(
            {
                "OPENROUTER_API_KEY_PARAMETER": "/noticias/openrouter-api-key",
                "LLM_MODEL_ID": "otro-modelo",
            },
            ssm,
        )
    assert summarizer.model_id == "otro-modelo"
