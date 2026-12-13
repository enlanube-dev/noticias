from dataclasses import dataclass
from urllib.error import HTTPError
from urllib.request import Request, urlopen

USER_AGENT = "noticias-enlanube/0.1 (+https://noticias.enlanube.dev)"
ACCEPT = "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.1"
MAX_BYTES = 5 * 1024 * 1024
NOT_MODIFIED = 304


class FeedTooLargeError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class FeedState:
    etag: str | None = None
    last_modified: str | None = None


@dataclass(frozen=True, slots=True)
class FetchResult:
    content: bytes | None
    state: FeedState

    @property
    def not_modified(self) -> bool:
        return self.content is None


def fetch(url: str, state: FeedState, timeout: float = 20.0) -> FetchResult:
    if not url.startswith("https://"):
        raise ValueError(f"solo se aceptan urls https: {url}")
    headers = {"User-Agent": USER_AGENT, "Accept": ACCEPT}
    if state.etag:
        headers["If-None-Match"] = state.etag
    if state.last_modified:
        headers["If-Modified-Since"] = state.last_modified
    try:
        with urlopen(Request(url, headers=headers), timeout=timeout) as response:
            content = response.read(MAX_BYTES + 1)
            new_state = FeedState(
                etag=response.headers.get("ETag"),
                last_modified=response.headers.get("Last-Modified"),
            )
    except HTTPError as error:
        if error.code == NOT_MODIFIED:
            return FetchResult(content=None, state=state)
        raise
    if len(content) > MAX_BYTES:
        raise FeedTooLargeError(f"el feed supera {MAX_BYTES} bytes: {url}")
    return FetchResult(content=content, state=new_state)
