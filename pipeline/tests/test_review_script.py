import importlib.util
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from noticias.models import Item, Status, Summary
from noticias.repo import NewsRepository

from conftest import NOW, TABLE_NAME

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review.py"
SUMMARY = Summary(
    title_es="Amazon RDS admite backups automatizados entre regiones",
    summary_es="Amazon RDS for SQL Server y Amazon RDS for Oracle admiten backups.",
    key_points=("Hasta 256 TiB.",),
    services=(),
    regions=(),
)


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("review_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


review = load_script()


def flag(repo: NewsRepository, item: Item, summary: Summary | None = SUMMARY) -> None:
    repo.put_new(item, NOW)
    repo.save_result(
        item.id,
        status=Status.NEEDS_REVIEW,
        summary=summary,
        issues=["cifra que no está en la fuente: 5"],
        model_id="m",
        prompt_version="v3",
        now=NOW,
    )


def run(table: Any, *arguments: str) -> None:
    args = review.build_parser().parse_args(["--table", TABLE_NAME, *arguments])
    review.run(args)


def test_resolve_by_url_full_id_and_prefix(repo: NewsRepository, rds_item: Item) -> None:
    flag(repo, rds_item)
    for reference in (rds_item.url + "?trk=x", rds_item.id, rds_item.id[:10]):
        assert review.resolve(repo, reference)["id"] == rds_item.id


@pytest.mark.parametrize("reference", ["abc", "0" * 64, "ffffffffff"])
def test_resolve_rejects_unknown_or_short(
    repo: NewsRepository, rds_item: Item, reference: str
) -> None:
    flag(repo, rds_item)
    with pytest.raises(review.ReviewError):
        review.resolve(repo, reference)


def test_list_shows_queue_with_issues(
    repo: NewsRepository, table: Any, rds_item: Item, capsys: pytest.CaptureFixture[str]
) -> None:
    flag(repo, rds_item)
    run(table, "list")
    output = capsys.readouterr().out
    assert "1 noticias en revisión" in output
    assert rds_item.id[:12] in output
    assert "cifra que no está en la fuente: 5" in output


def test_approve_with_yes_publishes(repo: NewsRepository, table: Any, rds_item: Item) -> None:
    flag(repo, rds_item)
    run(table, "approve", rds_item.id[:10], "--yes")
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.PUBLISHED.value


def test_approve_without_confirmation_changes_nothing(
    repo: NewsRepository, table: Any, rds_item: Item, monkeypatch: pytest.MonkeyPatch
) -> None:
    flag(repo, rds_item)
    monkeypatch.setattr("builtins.input", lambda _: "n")
    run(table, "approve", rds_item.id)
    stored = repo.get(rds_item.id)
    assert stored is not None
    assert stored["status"] == Status.NEEDS_REVIEW.value


def test_approve_rejects_missing_summary(repo: NewsRepository, table: Any, rds_item: Item) -> None:
    flag(repo, rds_item, summary=None)
    with pytest.raises(review.ReviewError):
        run(table, "approve", rds_item.id, "--yes")


def test_requeue_and_discard(repo: NewsRepository, table: Any, rds_item: Item) -> None:
    other = replace(rds_item, url="https://aws.amazon.com/about-aws/whats-new/2026/12/other/")
    flag(repo, rds_item)
    flag(repo, other)
    run(table, "requeue", rds_item.id, "--yes")
    run(table, "discard", other.id, "--yes")
    requeued = repo.get(rds_item.id)
    discarded = repo.get(other.id)
    assert requeued is not None
    assert discarded is not None
    assert requeued["status"] == Status.PENDING.value
    assert discarded["review"] == "discarded"
    with pytest.raises(review.ReviewError):
        run(table, "requeue", rds_item.id, "--yes")
