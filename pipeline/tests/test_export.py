from datetime import UTC, datetime
from typing import Any

import pytest

from noticias.export import ExportError, build_entries, source_slug

from conftest import NEWS_BLOG, WHATS_NEW


@pytest.mark.parametrize(
    ("url", "slug"),
    [
        (
            "https://aws.amazon.com/about-aws/whats-new/2026/12/account-resolution-center/",
            "account-resolution-center",
        ),
        ("https://aws.amazon.com/blogs/aws/Big_News.html", "big-news"),
        ("https://aws.amazon.com/about-aws/whats-new/2026/12/a--b?x=1", "a-b"),
        ("https://aws.amazon.com/", ""),
    ],
)
def test_source_slug(url: str, slug: str) -> None:
    assert source_slug(url) == slug


def record(item_id: str, url: str, published: datetime, source: str = WHATS_NEW.id) -> Any:
    return {
        "id": item_id,
        "provider": "aws",
        "source": source,
        "url": url,
        "published_at": published.isoformat(),
        "title_en": "Title",
        "title_es": "Título",
        "summary_es": "Resumen.",
        "key_points": ["Punto."],
        "services": ["Amazon S3"],
        "regions": ["us-east-1", "South America (São Paulo)", "us-east-1"],
        "model_id": "anthropic/claude-haiku-5.5",
        "prompt_version": "v3",
        "source_text": "no se exporta",
        "status": "PUBLISHED",
    }


def test_build_entries_paths_and_fields() -> None:
    entries = build_entries(
        [
            record(
                "a" * 64,
                "https://aws.amazon.com/blogs/aws/launch/",
                datetime(2026, 11, 30, 23, tzinfo=UTC),
                NEWS_BLOG.id,
            ),
            record("b" * 64, "https://aws.amazon.com/", datetime(2026, 12, 2, tzinfo=UTC)),
        ],
        [WHATS_NEW, NEWS_BLOG],
    )
    assert [entry["id"] for entry in entries] == ["2026/12/bbbbbbbbbbbb", "2026/11/launch"]
    blog = entries[1]
    assert blog["source_name"] == "AWS News Blog"
    assert blog["title"] == "Título"
    assert "source_text" not in blog
    assert "status" not in blog
    assert blog["regions"] == [
        {"code": "us-east-1", "name": "US East (N. Virginia)"},
        {"code": "sa-east-1", "name": "South America (Sao Paulo)"},
    ]


def test_colliding_slugs_keep_the_oldest_stable() -> None:
    url = "https://aws.amazon.com/about-aws/whats-new/2026/12/same/"
    older = record("c" * 64, url, datetime(2026, 12, 1, tzinfo=UTC))
    newer = record("d" * 64, url + "?v=2", datetime(2026, 12, 5, tzinfo=UTC))
    first = build_entries([older], [WHATS_NEW])
    both = build_entries([newer, older], [WHATS_NEW])
    assert first[0]["id"] == "2026/12/same"
    assert [entry["id"] for entry in both] == ["2026/12/same-dddddddd", "2026/12/same"]


def test_unknown_source_is_an_error() -> None:
    with pytest.raises(ExportError, match="fuente desconocida"):
        build_entries(
            [record("e" * 64, "https://x.dev/a/", datetime(2026, 12, 1, tzinfo=UTC), "otra")],
            [WHATS_NEW],
        )


def test_collision_suffix_is_checked_again() -> None:
    base = "https://aws.amazon.com/about-aws/whats-new/2026/12/"
    first = record("a" * 64, base + "same/", datetime(2026, 12, 1, tzinfo=UTC))
    clash = record("e" * 64, base + "same-dddddddd/", datetime(2026, 12, 2, tzinfo=UTC))
    second = record("d" * 64, base + "same/?v=2", datetime(2026, 12, 3, tzinfo=UTC))
    entries = build_entries([first, clash, second], [WHATS_NEW])
    ids = [entry["id"] for entry in entries]
    assert ids == ["2026/12/same-dddddddddddddddd", "2026/12/same-dddddddd", "2026/12/same"]
    assert len(set(ids)) == len(ids)
