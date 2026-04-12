#!/usr/bin/env python3
"""
Database Migration Runner

Run this script to apply database migrations.
"""
import sys
import argparse
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from alembic.config import Config
from alembic import command


def main():
    parser = argparse.ArgumentParser(description="Database migration runner")
    parser.add_argument(
        "action",
        choices=["upgrade", "downgrade", "current", "history", "revision"],
        help="Migration action",
    )
    parser.add_argument(
        "--revision",
        "-r",
        help="Target revision (for upgrade/downgrade)",
        default="head",
    )
    parser.add_argument(
        "--message",
        "-m",
        help="Migration message (for revision)",
        default=None,
    )
    parser.add_argument(
        "--sql",
        action="store_true",
        help="Generate SQL instead of running",
    )

    args = parser.parse_args()

    # Get the alembic configuration
    alembic_dir = project_root / "migrations"
    alembic_ini = project_root / "alembic.ini"

    if not alembic_ini.exists():
        print(f"Error: alembic.ini not found at {alembic_ini}")
        return 1

    config = Config(str(alembic_ini))
    config.set_main_option("script_location", str(alembic_dir))

    try:
        if args.action == "upgrade":
            print(f"Upgrading to {args.revision}...")
            command.upgrade(config, args.revision, sql=args.sql)
            print("Upgrade complete.")

        elif args.action == "downgrade":
            print(f"Downgrading to {args.revision}...")
            command.downgrade(config, args.revision, sql=args.sql)
            print("Downgrade complete.")

        elif args.action == "current":
            command.current(config)

        elif args.action == "history":
            command.history(config)

        elif args.action == "revision":
            message = args.message or "Auto-generated migration"
            command.revision(config, autogenerate=True, message=message)
            print(f"New migration created: {message}")

    except Exception as e:
        print(f"Error: {e}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
