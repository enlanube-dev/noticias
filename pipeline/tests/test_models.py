import pytest

from noticias.models import canonical_url, item_id


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "http://AWS.Amazon.com/blogs/aws/post/?utm_source=x&b=2&a=1#top",
            "https://aws.amazon.com/blogs/aws/post/?a=1&b=2",
        ),
        (
            "https://aws.amazon.com/about-aws/whats-new/2026/12/x/?sc_channel=el&trk=abc",
            "https://aws.amazon.com/about-aws/whats-new/2026/12/x/",
        ),
        ("https://aws.amazon.com", "https://aws.amazon.com/"),
        ("https://example.com:8443/a", "https://example.com:8443/a"),
    ],
)
def test_canonical_url(url: str, expected: str) -> None:
    assert canonical_url(url) == expected


def test_canonical_url_is_idempotent() -> None:
    url = "http://AWS.amazon.com/a/?utm_medium=rss&z=1&a=2#frag"
    assert canonical_url(canonical_url(url)) == canonical_url(url)


def test_item_id_ignores_tracking_and_scheme() -> None:
    plain = item_id("https://aws.amazon.com/blogs/aws/post/")
    tracked = item_id("http://aws.amazon.com/blogs/aws/post/?utm_campaign=x")
    assert plain == tracked
    assert len(plain) == 64
