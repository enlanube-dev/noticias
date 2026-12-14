import argparse
import html
import os
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from noticias.config import load_sources
from noticias.models import Item, Summary, item_id
from noticias.sources import get_adapter
from noticias.sources.http import FeedState, fetch
from noticias.summarize.fidelity import check
from noticias.summarize.llm import (
    OPENROUTER,
    PROVIDERS,
    ClaudeSummarizer,
    SummaryError,
    build_summarizer,
)

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Result:
    item: Item
    summary: Summary | None = None
    issues: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0


def collect(
    sources_file: Path, per_source: int, limit: int, urls: Sequence[str] = ()
) -> list[Item]:
    items: list[Item] = []
    wanted = {item_id(url) for url in urls}
    chosen: list[Item] = []
    for source in load_sources(sources_file):
        result = fetch(source.url, FeedState())
        parsed = get_adapter(source.adapter).parse(source, result.content or b"")
        chosen += [item for item in parsed if item.id in wanted]
        items += [item for item in parsed[:per_source] if item.id not in wanted]
    missing = wanted - {item.id for item in chosen}
    if missing:
        raise SystemExit(f"{len(missing)} de las URL pedidas ya no están en los feeds")
    items.sort(key=lambda item: item.published_at, reverse=True)
    return chosen + items[: max(limit - len(chosen), 0)]


def evaluate(summarizer: ClaudeSummarizer, item: Item) -> Result:
    started = datetime.now(UTC)
    result = Result(item=item)
    try:
        result.summary = summarizer.summarize(item)
    except SummaryError as error:
        result.issues = [str(error)]
    else:
        result.issues = check(result.summary, item)
    usage = summarizer.last_usage
    result.input_tokens = getattr(usage, "input_tokens", 0) or 0
    result.output_tokens = getattr(usage, "output_tokens", 0) or 0
    result.seconds = (datetime.now(UTC) - started).total_seconds()
    return result


def render_result(position: int, result: Result) -> list[str]:
    item, summary = result.item, result.summary
    status = "PUBLISHED" if summary and not result.issues else "NEEDS_REVIEW"
    lines = [
        f"## {position}. {item.title_en}",
        "",
        f"- Fuente: [{item.source}]({item.url}) · {item.published_at:%Y-%m-%d %H:%M} UTC",
        f"- Estado: **{status}** · {result.input_tokens} entrada / {result.output_tokens} salida"
        f" · {result.seconds:.1f} s",
    ]
    lines += [f"- Problema: {issue}" for issue in result.issues]
    if summary:
        lines += ["", f"### {summary.title_es}", "", summary.summary_es, ""]
        lines += [f"- {point}" for point in summary.key_points]
        lines += [
            "",
            f"Servicios: {', '.join(summary.services) or '—'}",
            f"Regiones: {', '.join(summary.regions) or '—'}",
        ]
    lines += [
        "",
        "<details><summary>Texto fuente</summary>",
        "",
        "<pre>",
        html.escape(item.source_text),
        "</pre>",
        "</details>",
        "",
    ]
    return lines


def render(results: list[Result], model_id: str, prompt_version: str) -> str:
    published = sum(1 for result in results if result.summary and not result.issues)
    lines = [
        f"# Evaluación de resúmenes · {datetime.now(UTC):%Y-%m-%d %H:%M} UTC",
        "",
        f"- Modelo: `{model_id}` · prompt `{prompt_version}`",
        f"- Noticias: {len(results)} · publicables: {published}"
        f" · a revisión: {len(results) - published}",
        f"- Tokens: {sum(result.input_tokens for result in results)} entrada"
        f" / {sum(result.output_tokens for result in results)} salida",
        "",
    ]
    for position, result in enumerate(results, 1):
        lines += render_result(position, result)
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Resume noticias reales y genera un reporte.")
    parser.add_argument("--limit", type=int, default=15)
    parser.add_argument("--per-source", type=int, default=10)
    parser.add_argument("--provider", choices=PROVIDERS, default=OPENROUTER)
    parser.add_argument("--model", default=None)
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--profile", default=None)
    parser.add_argument("--sources", type=Path, default=ROOT / "config" / "sources.yaml")
    parser.add_argument("--output", type=Path, default=ROOT / "reports")
    parser.add_argument(
        "--url", action="append", default=[], help="incluye siempre esta noticia (repetible)"
    )
    args = parser.parse_args()

    summarizer = build_summarizer(
        args.provider,
        region=args.region,
        model_id=args.model,
        api_key=os.environ.get("OPENROUTER_API_KEY"),
        profile=args.profile,
    )
    items = collect(args.sources, args.per_source, args.limit, args.url)
    results = []
    for position, item in enumerate(items, 1):
        result = evaluate(summarizer, item)
        status = "ok" if result.summary and not result.issues else "revisar"
        print(f"[{position}/{len(items)}] {status}: {item.title_en}")
        results.append(result)

    args.output.mkdir(parents=True, exist_ok=True)
    report = args.output / f"eval-{datetime.now(UTC):%Y%m%d-%H%M%S}.md"
    report.write_text(
        render(results, summarizer.model_id, summarizer.prompt_version), encoding="utf-8"
    )
    print(f"Reporte: {report}")


if __name__ == "__main__":
    main()
