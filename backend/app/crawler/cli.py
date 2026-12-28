import argparse
from pathlib import Path
import sys

from app.crawler.client import AtwikiClient
from app.crawler.service import sync_ms, sync_references
from app.db.repository import Repository
from app.db.schema import init_db

ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_DB = ROOT_DIR / "data" / "btop.sqlite3"
DEFAULT_CACHE = ROOT_DIR / "data" / "html_cache"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GBO2 atwiki crawler CLI")
    parser.add_argument("target", choices=["refs", "ms", "all"], help="Crawl target")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="SQLite DB path")
    parser.add_argument("--cache", default=str(DEFAULT_CACHE), help="HTML cache directory")
    parser.add_argument("--delay", type=float, default=0.8, help="Delay seconds between HTTP requests")
    parser.add_argument("--refresh", action="store_true", help="Ignore HTML cache and re-fetch")
    parser.add_argument("--page-ids", nargs="*", help="Optional specific MS page IDs")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of MS pages")
    args = parser.parse_args(argv)

    conn = init_db(args.db)
    repo = Repository(conn)
    client = AtwikiClient(cache_dir=Path(args.cache), delay_sec=args.delay)

    if args.target in ("refs", "all"):
        res_refs = sync_references(repo, client, force_refresh=args.refresh)
        print(f"[REFS] {res_refs}")

    if args.target in ("ms", "all"):
        res_ms = sync_ms(
            repo,
            client,
            page_ids=args.page_ids,
            force_refresh=args.refresh,
            limit=args.limit,
        )
        print(f"[MS] {res_ms}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
