from datetime import UTC, datetime
from email.message import Message
from io import BytesIO
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request

import pytest

from noticias.sources import get_adapter, http
from noticias.sources.http import FeedState, FeedTooLargeError, fetch

from conftest import NEWS_BLOG, WHATS_NEW, feed_bytes


def test_whats_new_adapter_parses_real_feed() -> None:
    items = get_adapter("aws_whats_new").parse(WHATS_NEW, feed_bytes("aws-whats-new.xml"))
    assert len(items) == 3
    first = items[0]
    assert first.title_en == "OpenAI GPT-6.3 Astra is generally available on Amazon Bedrock"
    assert first.url.startswith("https://aws.amazon.com/about-aws/whats-new/2026/12/")
    assert first.published_at == datetime(2026, 12, 11, 18, 54, tzinfo=UTC)
    assert first.provider == "aws"
    assert first.source == "aws-whats-new"
    assert first.categories == ("amazon-bedrock",)
    assert "<p>" not in first.source_text
    assert "general availability of OpenAI GPT-6.3 Astra" in first.source_text
    assert items[1].categories == ()
    assert items[2].categories == ("amazon-rds",)


def test_news_blog_adapter_uses_full_content() -> None:
    items = get_adapter("rss").parse(NEWS_BLOG, feed_bytes("aws-news-blog.xml"))
    assert len(items) == 2
    first = items[0]
    assert first.title_en == "AWS helps agents do more with your data"
    assert first.published_at == datetime(2026, 12, 2, 16, 31, 2, tzinfo=UTC)
    assert "Amazon S3 Tables" in first.categories
    assert len(first.source_text) > 5_000
    assert "&lt;" not in first.source_text


def test_adapter_skips_incomplete_entries() -> None:
    feed = (
        b'<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>'
        b"<item><title>Sin link</title><description>x</description>"
        b"<pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate></item>"
        b"<item><title>Sin fecha</title><link>https://aws.amazon.com/a</link>"
        b"<description>x</description></item>"
        b"<item><title>Http</title><link>http://aws.amazon.com/b</link><description>x</description>"
        b"<pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate></item>"
        b"<item><title>Ok</title><link>https://aws.amazon.com/c?utm_source=rss</link>"
        b"<description>texto</description><pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate></item>"
        b"</channel></rss>"
    )
    items = get_adapter("rss").parse(NEWS_BLOG, feed)
    assert [item.title_en for item in items] == ["Ok"]
    assert items[0].url == "https://aws.amazon.com/c"


class FakeResponse:
    def __init__(self, body: bytes, headers: dict[str, str]) -> None:
        self._body = body
        self.headers = headers

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, size: int) -> bytes:
        return self._body[:size]


def test_fetch_sends_conditional_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        seen["headers"] = dict(request.header_items())
        return FakeResponse(b"<rss/>", {"ETag": '"v2"', "Last-Modified": "Sat, 12 Dec 2026"})

    monkeypatch.setattr(http, "urlopen", fake_urlopen)
    result = fetch("https://aws.amazon.com/feed", FeedState(etag='"v1"', last_modified="Fri"))
    assert result.content == b"<rss/>"
    assert result.state == FeedState(etag='"v2"', last_modified="Sat, 12 Dec 2026")
    assert seen["headers"]["If-none-match"] == '"v1"'
    assert seen["headers"]["If-modified-since"] == "Fri"
    assert seen["headers"]["User-agent"] == http.USER_AGENT


def test_fetch_not_modified_keeps_state(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        raise HTTPError(request.full_url, 304, "Not Modified", Message(), None)

    monkeypatch.setattr(http, "urlopen", fake_urlopen)
    state = FeedState(last_modified="Fri")
    result = fetch("https://aws.amazon.com/feed", state)
    assert result.not_modified
    assert result.state == state


def test_fetch_rejects_large_feeds(monkeypatch: pytest.MonkeyPatch) -> None:
    body = b"x" * (http.MAX_BYTES + 10)
    monkeypatch.setattr(http, "urlopen", lambda request, timeout: FakeResponse(body, {}))
    with pytest.raises(FeedTooLargeError):
        fetch("https://aws.amazon.com/feed", FeedState())


def test_fetch_requires_https() -> None:
    with pytest.raises(ValueError, match="https"):
        fetch("http://aws.amazon.com/feed", FeedState())


def test_adapter_skips_links_to_other_hosts() -> None:
    feed = (
        b'<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>'
        b"<item><title>Otro</title><link>https://evil.example/a</link><description>x</description>"
        b"<pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate></item>"
        b"<item><title>Userinfo</title><link>https://aws.amazon.com@evil.example/b</link>"
        b"<description>x</description><pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate></item>"
        b"<item><title>Ok</title><link>https://aws.amazon.com/blogs/aws/c/</link>"
        b"<description>x</description><pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate></item>"
        b"</channel></rss>"
    )
    items = get_adapter("rss").parse(NEWS_BLOG, feed)
    assert [item.title_en for item in items] == ["Ok"]


@pytest.mark.parametrize("target", ["http://aws.amazon.com/feed", "ftp://aws.amazon.com/feed"])
def test_redirects_must_stay_on_https(target: str) -> None:
    handler = http.HttpsOnlyRedirectHandler()
    request = Request("https://aws.amazon.com/feed")
    with pytest.raises(http.InsecureRedirectError):
        handler.redirect_request(request, BytesIO(), 301, "Moved", Message(), target)


def test_redirects_to_https_are_followed() -> None:
    handler = http.HttpsOnlyRedirectHandler()
    request = Request("https://aws.amazon.com/feed")
    redirected = handler.redirect_request(
        request, BytesIO(), 301, "Moved", Message(), "https://aws.amazon.com/feed/"
    )
    assert redirected is not None
    assert redirected.full_url == "https://aws.amazon.com/feed/"
