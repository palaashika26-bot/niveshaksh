"""CLI for seeding a migrated database from the local research archive."""

import argparse
from pathlib import Path

from app.config import Settings
from app.database import create_database_engine
from app.research_seed import seed_research


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="The research ZIP or extracted Niveshaksh_dataset directory")
    args = parser.parse_args()
    try:
        engine = create_database_engine(Settings())
    except ValueError as error:
        parser.error(str(error))
    try:
        with engine.begin() as connection:
            counts = seed_research(connection, args.dataset)
    finally:
        engine.dispose()
    for name, count in counts.items():
        print(f"{name}: {count}")


if __name__ == "__main__":
    main()
