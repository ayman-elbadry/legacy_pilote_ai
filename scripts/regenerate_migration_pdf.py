"""Rebuild a migration PDF from local evidence without starting or resuming a job."""
import argparse
import sys
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import get_settings
from app.database.session import database
from app.repositories.store import Store
from app.services.report_pdf import generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("migration_id", type=UUID)
    args = parser.parse_args()
    settings = get_settings()
    engine, sessions = database(settings)
    try:
        run_id = str(args.migration_id)
        generate(settings, Store(sessions), run_id)
        print((settings.data_dir / "migrations" / run_id / "report/migration.pdf").resolve())
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
