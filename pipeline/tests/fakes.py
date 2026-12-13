import json
from dataclasses import dataclass, field
from typing import Any

from noticias.models import Item, Summary


@dataclass
class Block:
    text: str
    type: str = "text"


@dataclass
class Response:
    content: list[Block]
    stop_reason: str = "end_turn"
    usage: dict[str, int] = field(default_factory=lambda: {"input_tokens": 1, "output_tokens": 1})


class FakeMessages:
    def __init__(self, response: Response) -> None:
        self.response = response
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Response:
        self.calls.append(kwargs)
        return self.response


class FakeClient:
    def __init__(self, response: Response) -> None:
        self.messages = FakeMessages(response)


def json_response(payload: dict[str, Any], stop_reason: str = "end_turn") -> Response:
    return Response(
        content=[Block(json.dumps(payload, ensure_ascii=False))], stop_reason=stop_reason
    )


class StaticSummarizer:
    model_id = "fake-model"
    prompt_version = "v1"

    def __init__(self, result: Summary | Exception) -> None:
        self.result = result
        self.calls: list[Item] = []

    def summarize(self, item: Item) -> Summary:
        self.calls.append(item)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result
