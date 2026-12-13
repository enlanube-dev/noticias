from pathlib import Path

import pytest

from noticias.config import ConfigError, load_sources

REPO_CONFIG = Path(__file__).resolve().parents[2] / "config" / "sources.yaml"


def write(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "sources.yaml"
    path.write_text(content, encoding="utf-8")
    return path


def test_repository_config_is_valid() -> None:
    sources = load_sources(REPO_CONFIG)
    assert {source.id for source in sources} == {"aws-whats-new", "aws-news-blog"}
    assert all(source.provider == "aws" for source in sources)
    assert {source.name for source in sources} == {"AWS What's New", "AWS News Blog"}


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("sources: []", "no hay fuentes"),
        ("otra: 1", "no hay fuentes"),
        (
            "sources:\n  - id: a\n    name: A\n    provider: aws\n    adapter: rss\n",
            "faltan campos: url",
        ),
        (
            "sources:\n  - id: A_B\n    name: A\n    provider: aws\n    adapter: rss\n    url: https://x.dev/f\n",
            "id inválido",
        ),
        (
            "sources:\n  - id: a\n    name: A\n    provider: aws\n    adapter: atom\n    url: https://x.dev/f\n",
            "adapter desconocido",
        ),
        (
            "sources:\n  - id: a\n    name: A\n    provider: aws\n    adapter: rss\n    url: http://x.dev/f\n",
            "https",
        ),
        (
            "sources:\n"
            "  - {id: a, name: A, provider: aws, adapter: rss, url: 'https://x.dev/1'}\n"
            "  - {id: a, name: A, provider: aws, adapter: rss, url: 'https://x.dev/2'}\n",
            "duplicados",
        ),
    ],
)
def test_invalid_configs(tmp_path: Path, content: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        load_sources(write(tmp_path, content))
