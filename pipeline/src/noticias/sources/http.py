from dataclasses import dataclass
from email.message import Message
from typing import IO, Any
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, OpenerDirector, Request, build_opener

USER_AGENT = "noticias-enlanube/0.1 (+https://noticias.enlanube.dev)"
ACCEPT = "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.1"
MAX_BYTES = 5 * 1024 * 1024
NOT_MODIFIED = 304


class FeedTooLargeError(RuntimeError):
    pass


class InsecureRedirectError(RuntimeError):
    pass


class HttpsOnlyRedirectHandler(HTTPRedirectHandler):
    def redirect_request(
        self,
        req: Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: Message,
        newurl: str,
    ) -> Request | None:
        if not newurl.startswith("https://"):
            raise InsecureRedirectError(f"redirección a una url no https: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER: OpenerDirector = build_opener(HttpsOnlyRedirectHandler())


def urlopen(request: Request, timeout: float) -> Any:
    return _OPENER.open(request, timeout=timeout)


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
