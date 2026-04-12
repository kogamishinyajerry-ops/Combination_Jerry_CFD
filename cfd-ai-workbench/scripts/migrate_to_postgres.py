#!/usr/bin/env python3
"""
PostgreSQL 迁移脚本

从 SQLite 迁移到 PostgreSQL。
"""

import sys
import argparse
import logging
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.migration import migrate_to_postgresql, get_postgresql_url


def setup_logging(verbose: bool = False):
    """设置日志"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


def main():
    parser = argparse.ArgumentParser(
        description="Migrate CFD-AI Workbench database from SQLite to PostgreSQL"
    )

    parser.add_argument(
        "--sqlite",
        type=str,
        default="workspace/cfd_ai_workbench.db",
        help="Path to SQLite database file",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="localhost",
        help="PostgreSQL host",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5432,
        help="PostgreSQL port",
    )
    parser.add_argument(
        "--database",
        type=str,
        default="cfd_ai",
        help="PostgreSQL database name",
    )
    parser.add_argument(
        "--user",
        type=str,
        default="postgres",
        help="PostgreSQL user",
    )
    parser.add_argument(
        "--password",
        type=str,
        default="",
        help="PostgreSQL password",
    )
    parser.add_argument(
        "--url",
        type=str,
        default=None,
        help="Full PostgreSQL URL (overrides individual connection params)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1000,
        help="Batch size for data migration",
    )
    parser.add_argument(
        "--drop-existing",
        action="store_true",
        help="Drop existing tables in PostgreSQL before migration",
    )
    parser.add_argument(
        "--no-indexes",
        action="store_true",
        help="Skip creating optimization indexes",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip migration validation",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Verbose output",
    )

    args = parser.parse_args()
    setup_logging(args.verbose)

    # 构建 PostgreSQL URL
    if args.url:
        postgres_url = args.url
    else:
        postgres_url = get_postgresql_url(
            host=args.host,
            port=args.port,
            database=args.database,
            user=args.user,
            password=args.password,
        )

    logging.info(f"Starting migration from {args.sqlite} to {postgres_url}")

    # 执行迁移
    import asyncio

    async def run_migration():
        result = await migrate_to_postgresql(
            sqlite_path=args.sqlite,
            postgres_url=postgres_url,
            batch_size=args.batch_size,
            drop_existing=args.drop_existing,
            create_indexes=not args.no_indexes,
            validate=not args.no_validate,
        )

        # 打印结果
        print("\n" + "=" * 60)
        print("Migration Results")
        print("=" * 60)
        print(f"Total tables: {result['total_tables']}")
        print(f"Successful: {result['successful']}")
        print(f"Failed: {result['failed']}")
        print(f"Total rows migrated: {result['total_rows']}")

        if result['failed'] > 0:
            print("\nFailed tables:")
            for table, info in result['tables'].items():
                if not info['success']:
                    print(f"  - {table}: {info['error']}")

        if 'validation' in result:
            validation = result['validation']
            print("\nValidation:")
            print(f"  SQLite tables: {validation['sqlite_tables']}")
            print(f"  PostgreSQL tables: {validation['postgres_tables']}")
            print(f"  Valid: {validation['valid']}")

            if validation['mismatches']:
                print("\nRow count mismatches:")
                for mismatch in validation['mismatches']:
                    print(f"  - {mismatch['table']}: "
                          f"SQLite={mismatch['sqlite']}, "
                          f"PostgreSQL={mismatch['postgres']}")

        print("=" * 60)

        return result['failed'] == 0

    success = asyncio.run(run_migration())
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
