import argparse
import json
import sys
import textwrap
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import boto3

from noticias.models import Status, item_id
from noticias.repo import NewsRepository

MIN_PREFIX = 6
SHORT_ID = 12
QUEUE_LIMIT = 500
WIDTH = 100


class ReviewError(RuntimeError):
    pass


def resolve(repo: NewsRepository, reference: str) -> dict[str, Any]:
    reference = reference.strip()
    if reference.startswith(("http://", "https://")):
        reference = item_id(reference)
    if len(reference) == 64:
        record = repo.get(reference)
        if record is None:
            raise ReviewError(f"no existe la noticia {reference}")
        return record
    if len(reference) < MIN_PREFIX:
        raise ReviewError(f"el id necesita al menos {MIN_PREFIX} caracteres")
    found = repo.find_by_prefix(reference)
    if not found:
        raise ReviewError(f"no hay noticias cuyo id empiece con {reference}")
    if len(found) > 1:
        raise ReviewError(f"hay más de una noticia cuyo id empieza con {reference}")
    return found[0]


def _title(record: dict[str, Any]) -> str:
    return str(record.get("title_es") or record["title_en"])


def _wrap(text: str, indent: str = "  ") -> str:
    return textwrap.fill(text, WIDTH, initial_indent=indent, subsequent_indent=" " * len(indent))


def _issues(record: dict[str, Any]) -> list[str]:
    return [f"    - {issue}" for issue in record.get("fidelity_issues") or []]


def show_queue(repo: NewsRepository, discarded: bool) -> None:
    queue = repo.list_review_queue(QUEUE_LIMIT, discarded=discarded)
    print(f"{len(queue)} noticias en revisión")
    for record in queue:
        date = str(record["published_at"])[:10]
        flag = " (descartada)" if record.get("discarded_at") else ""
        empty = "" if record.get("title_es") else " (sin resumen)"
        print(f"\n{record['id'][:SHORT_ID]}  {date}  {_title(record)}{flag}{empty}")
        print("\n".join(_issues(record)))


def show_record(record: dict[str, Any], source: bool) -> None:
    lines = [
        f"id:         {record['id']}",
        f"estado:     {record['status']}",
        f"fuente:     {record['url']}",
        f"publicada:  {record['published_at']}",
        f"modelo:     {record.get('model_id', '-')} ({record.get('prompt_version', '-')})",
        "",
        f"original:   {record['title_en']}",
    ]
    if record.get("title_es"):
        lines += [
            f"título:     {record['title_es']}",
            "",
            "resumen:",
            _wrap(str(record["summary_es"])),
            "",
            "puntos clave:",
            *(_wrap(str(point), "  - ") for point in record.get("key_points") or []),
            "",
            f"servicios:  {', '.join(record.get('services') or []) or '-'}",
            f"regiones:   {', '.join(record.get('regions') or []) or '-'}",
        ]
    else:
        lines.append("(sin resumen)")
    lines += ["", "problemas:", *(_issues(record) or ["    (ninguno)"])]
    if source:
        lines += ["", "texto de la fuente:", _wrap(str(record["source_text"]))]
    print("\n".join(lines))


def confirm(question: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    answer = input(f"{question} [s/N] ").strip().lower()
    return answer in {"s", "si", "sí"}


def invoke_sweep(session: boto3.Session, function: str) -> dict[str, Any]:
    response = session.client("lambda").invoke(
        FunctionName=function,
        Payload=json.dumps({"action": "sweep", "min_age_minutes": 0}).encode(),
    )
    payload = json.loads(response["Payload"].read() or b"{}")
    if response.get("FunctionError"):
        raise ReviewError(f"falló el barrido: {payload.get('errorMessage', payload)}")
    return dict(payload)


def act(
    record: dict[str, Any],
    question: str,
    action: Callable[[str, datetime], bool],
    assume_yes: bool,
) -> bool:
    show_record(record, source=False)
    print()
    if not confirm(question, assume_yes):
        print("Sin cambios.")
        return False
    if not action(record["id"], datetime.now(UTC)):
        raise ReviewError("la noticia cambió de estado mientras tanto; vuelve a revisarla")
    return True


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Revisa las noticias retenidas por la verificación."
    )
    parser.add_argument("--table", default="noticias")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--profile")
    commands = parser.add_subparsers(dest="command", required=True)

    listing = commands.add_parser("list", help="lista las noticias en revisión")
    listing.add_argument("--all", action="store_true", help="incluye las descartadas")

    show = commands.add_parser("show", help="muestra una noticia con su resumen y la fuente")
    show.add_argument("id", help="id, prefijo del id o URL de la fuente")

    for name, text in (
        ("approve", "publica el resumen tal como está"),
        ("discard", "la saca de la cola sin publicarla"),
        ("requeue", "borra el resumen y la deja pendiente para volver a resumirla"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("id", help="id, prefijo del id o URL de la fuente")
        command.add_argument("--yes", action="store_true", help="no pide confirmación")
    commands.choices["requeue"].add_argument(
        "--now", action="store_true", help="invoca el barrido en el momento"
    )
    commands.choices["requeue"].add_argument("--function", default="noticias-summarize")
    return parser


def approve(repo: NewsRepository, record: dict[str, Any], args: argparse.Namespace) -> None:
    if record["status"] != Status.NEEDS_REVIEW.value or not record.get("title_es"):
        raise ReviewError("solo se aprueba una noticia en revisión que tenga resumen")
    if act(record, "¿Publicar este resumen?", repo.approve, args.yes):
        print("Publicada. El sitio se actualiza en la próxima corrida de publish-site.")


def discard(repo: NewsRepository, record: dict[str, Any], args: argparse.Namespace) -> None:
    if record["status"] != Status.NEEDS_REVIEW.value:
        raise ReviewError("solo se descarta una noticia en revisión")
    if act(record, "¿Descartar esta noticia?", repo.discard, args.yes):
        print("Descartada. Ya no aparece en la cola ni la revalida recheck.")


def requeue(
    repo: NewsRepository,
    record: dict[str, Any],
    args: argparse.Namespace,
    session: boto3.Session,
) -> None:
    if record["status"] == Status.PENDING.value:
        raise ReviewError("la noticia ya está pendiente")
    question = "¿Borrar el resumen y volver a resumirla?"
    if record["status"] == Status.PUBLISHED.value:
        question = "Está publicada: sale del sitio hasta que pase la verificación. " + question
    if not act(record, question, repo.requeue, args.yes):
        return
    if not args.now:
        print("Pendiente. La resume el próximo barrido diario, o usa --now.")
        return
    counts = invoke_sweep(session, args.function)
    print(f"Barrido: {json.dumps(counts, ensure_ascii=False)}")
    updated = repo.get(record["id"]) or record
    print(f"Estado: {updated['status']}")
    print("\n".join(_issues(updated)))


def run(args: argparse.Namespace) -> None:
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    repo = NewsRepository(session.resource("dynamodb").Table(args.table))
    if args.command == "list":
        show_queue(repo, discarded=args.all)
        return
    record = resolve(repo, args.id)
    if args.command == "show":
        show_record(record, source=True)
    elif args.command == "approve":
        approve(repo, record, args)
    elif args.command == "discard":
        discard(repo, record, args)
    else:
        requeue(repo, record, args, session)


def main() -> None:
    args = build_parser().parse_args()
    try:
        run(args)
    except ReviewError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
