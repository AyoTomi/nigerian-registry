import argparse
from datetime import date

from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import engine
from app.harvest import harvest
from app.openalex import OpenAlexClient

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Harvest Nigerian-affiliated works")
    parser.add_argument("--max-pages", type=int, default=1, help="100 records per page")
    parser.add_argument("--since", type=date.fromisoformat, help="publication date, YYYY-MM-DD")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--scope", choices=["affiliated", "about"], default="affiliated")
    args = parser.parse_args()
    key = settings.openalex_api_key.get_secret_value()
    if not key:
        raise SystemExit("Set OPENALEX_API_KEY in .env")
    run = harvest(sessionmaker(engine), OpenAlexClient(key), args.max_pages, args.since, args.resume, args.scope)
    print(f"{run.status}: fetched={run.records_fetched} created={run.records_created} "
          f"updated={run.records_updated} skipped={run.records_skipped} "
          f"failed={run.records_failed} {run.error_summary or ''}")
    raise SystemExit(0 if run.status == "completed" else 1)
