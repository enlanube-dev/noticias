import argparse
import json
from pathlib import Path

import boto3

from noticias.config import load_sources
from noticias.export import build_entries
from noticias.repo import NewsRepository

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--table", default="noticias")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--profile")
    parser.add_argument("--sources", type=Path, default=ROOT / "config" / "sources.yaml")
    parser.add_argument("--out", type=Path, default=ROOT / "site" / "data" / "news.json")
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    repo = NewsRepository(session.resource("dynamodb").Table(args.table))
    entries = build_entries(repo.list_published(), load_sources(args.sources))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"{len(entries)} noticias en {args.out}")


if __name__ == "__main__":
    main()
