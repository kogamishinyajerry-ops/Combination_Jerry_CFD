"""
PostgreSQL 数据库迁移工具

提供从 SQLite 迁移到 PostgreSQL 的完整解决方案。
"""

from __future__ import annotations

import logging
import asyncio
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
import json

from sqlalchemy import (
    create_engine,
    text,
    inspect,
    MetaData,
    Table,
    Column,
    Integer,
    String,
    DateTime,
    Float,
    Boolean,
    JSON,
    Index,
    CheckConstraint,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import QueuePool
from sqlalchemy.dialects.postgresql import JSONB, UUID

logger = logging.getLogger(__name__)


class PostgreSQLMigrationError(Exception):
    """PostgreSQL 迁移错误"""
    pass


class PostgreSQLMigrator:
    """
    PostgreSQL 迁移器

    支持从 SQLite 迁移到 PostgreSQL，包括：
    - 表结构迁移
    - 数据迁移
    - 索引创建
    - 约束迁移
    - 数据类型转换
    """

    def __init__(
        self,
        sqlite_path: str | Path,
        postgres_url: str,
        batch_size: int = 1000,
        drop_existing: bool = False,
    ):
        self.sqlite_path = Path(sqlite_path)
        self.postgres_url = postgres_url
        self.batch_size = batch_size
        self.drop_existing = drop_existing

        # 创建引擎
        self.sqlite_engine = create_engine(
            f"sqlite:///{self.sqlite_path}",
            connect_args={"check_same_thread": False},
        )
        self.postgres_engine = create_engine(
            self.postgres_url,
            poolclass=QueuePool,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
        )

        # 类型映射
        self.type_mapping = {
            "VARCHAR": String,
            "TEXT": String,
            "INTEGER": Integer,
            "BIGINT": Integer,
            "REAL": Float,
            "FLOAT": Float,
            "BOOLEAN": Boolean,
            "DATETIME": DateTime,
            "DATE": DateTime,
            "JSON": JSONB,
            "JSONB": JSONB,
        }

    def _get_sqlite_tables(self) -> List[str]:
        """获取 SQLite 表列表"""
        inspector = inspect(self.sqlite_engine)
        return inspector.get_table_names()

    def _get_sqlite_table_schema(self, table_name: str) -> Dict[str, Any]:
        """获取 SQLite 表结构"""
        inspector = inspect(self.sqlite_engine)
        columns = inspector.get_columns(table_name)
        indexes = inspector.get_indexes(table_name)
        foreign_keys = inspector.get_foreign_keys(table_name)
        primary_keys = inspector.get_pk_constraint(table_name)

        return {
            "columns": columns,
            "indexes": indexes,
            "foreign_keys": foreign_keys,
            "primary_keys": primary_keys,
        }

    def _convert_sqlite_type_to_postgres(self, sqlite_type: str) -> Any:
        """转换 SQLite 类型到 PostgreSQL"""
        sqlite_type_upper = sqlite_type.upper()

        # 处理 VARCHAR(n)
        if "VARCHAR" in sqlite_type_upper:
            match = sqlite_type_upper.replace("VARCHAR", "").strip("()")
            if match.isdigit():
                return String(int(match))
            return String

        # 处理 TEXT
        if sqlite_type_upper in ("TEXT", "VARCHAR"):
            return String

        # 处理 INTEGER
        if sqlite_type_upper in ("INTEGER", "INT"):
            return Integer

        # 处理 FLOAT/REAL
        if sqlite_type_upper in ("FLOAT", "REAL"):
            return Float

        # 处理 BOOLEAN
        if sqlite_type_upper == "BOOLEAN":
            return Boolean

        # 处理 DATETIME
        if "DATETIME" in sqlite_type_upper or "TIMESTAMP" in sqlite_type_upper:
            return DateTime

        # 默认为 String
        return String

    def _create_postgres_table(
        self,
        session: Session,
        table_name: str,
        schema: Dict[str, Any],
    ) -> None:
        """在 PostgreSQL 中创建表"""
        from sqlalchemy.schema import CreateTable, CreateIndex

        metadata = MetaData()
        columns = []
        primary_keys = []

        # 创建列
        for col_info in schema["columns"]:
            col_type = self._convert_sqlite_type_to_postgres(str(col_info["type"]))

            # 处理主键
            is_primary = col_info.get("primary_key", False)
            if is_primary:
                primary_keys.append(col_info["name"])

            # 处理 nullable
            nullable = col_info.get("nullable", True)

            # 处理默认值
            default = col_info.get("default")

            column = Column(
                col_info["name"],
                col_type,
                primary_key=is_primary,
                nullable=nullable,
                default=default,
            )
            columns.append(column)

        # 创建表
        table = Table(table_name, metadata, *columns)

        # 创建表 SQL
        create_sql = str CreateTable(table).replace("TABLE ", f"TABLE IF NOT EXISTS ")

        # 处理主键
        if primary_keys:
            pk_sql = f", PRIMARY KEY ({', '.join(primary_keys)})"
            create_sql = create_sql.rstrip(")") + pk_sql + ")"

        session.execute(text(create_sql))

        # 创建索引
        for index_info in schema.get("indexes", []):
            index_name = index_info["name"]
            column_names = index_info["column_names"]
            unique = index_info.get("unique", False)

            index_type = "UNIQUE" if unique else "INDEX"
            index_sql = (
                f"CREATE {index_type} IF NOT EXISTS {index_name} "
                f"ON {table_name} ({', '.join(column_names)})"
            )
            session.execute(text(index_sql))

        session.commit()

    def _migrate_table_data(
        self,
        source_session: Session,
        target_session: Session,
        table_name: str,
    ) -> int:
        """迁移表数据"""
        # 获取总行数
        count_result = source_session.execute(
            text(f"SELECT COUNT(*) FROM {table_name}")
        ).fetchone()
        total_rows = count_result[0] if count_result else 0

        if total_rows == 0:
            logger.info(f"Table {table_name} is empty, skipping data migration")
            return 0

        logger.info(f"Migrating {total_rows} rows from {table_name}")

        migrated = 0
        offset = 0

        while offset < total_rows:
            # 分批读取
            rows = source_session.execute(
                text(f"SELECT * FROM {table_name} LIMIT {self.batch_size} OFFSET {offset}")
            ).fetchall()

            if not rows:
                break

            # 获取列名
            columns = source_session.execute(
                text(f"PRAGMA table_info({table_name})"
            ).fetchall()

            column_names = [col[1] for col in columns]

            # 批量插入
            for row in rows:
                row_dict = dict(zip(column_names, row))

                # 处理 JSON 字段
                for key, value in row_dict.items():
                    if isinstance(value, str):
                        # 尝试解析 JSON
                        try:
                            parsed = json.loads(value)
                            row_dict[key] = json.dumps(parsed)
                        except (json.JSONDecodeError, TypeError):
                            pass

                # 构建插入语句
                columns_str = ", ".join(column_names)
                placeholders = ", ".join([f":{col}" for col in column_names])

                insert_sql = (
                    f"INSERT INTO {table_name} ({columns_str}) "
                    f"VALUES ({placeholders}) "
                    f"ON CONFLICT DO NOTHING"
                )

                target_session.execute(text(insert_sql), row_dict)

            target_session.commit()
            migrated += len(rows)
            offset += self.batch_size

            logger.info(f"Migrated {migrated}/{total_rows} rows from {table_name}")

        return migrated

    def migrate_table(self, table_name: str) -> Dict[str, Any]:
        """
        迁移单个表

        Args:
            table_name: 表名

        Returns:
            迁移结果统计
        """
        result = {
            "table": table_name,
            "success": False,
            "rows_migrated": 0,
            "error": None,
        }

        try:
            # 获取表结构
            schema = self._get_sqlite_table_schema(table_name)

            # 在 PostgreSQL 中创建表
            with self.postgres_engine.begin() as conn:
                # 如果需要，删除现有表
                if self.drop_existing:
                    conn.execute(text(f"DROP TABLE IF EXISTS {table_name} CASCADE"))
                    conn.commit()

                # 创建表
                postgres_session = Session(bind=self.postgres_engine)
                try:
                    self._create_postgres_table(postgres_session, table_name, schema)
                finally:
                    postgres_session.close()

            # 迁移数据
            sqlite_session = Session(bind=self.sqlite_engine)
            postgres_session = Session(bind=self.postgres_engine)

            try:
                rows_migrated = self._migrate_table_data(
                    sqlite_session, postgres_session, table_name
                )
                result["rows_migrated"] = rows_migrated
                result["success"] = True

                logger.info(f"Successfully migrated table {table_name}")

            finally:
                sqlite_session.close()
                postgres_session.close()

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error migrating table {table_name}: {e}")

        return result

    def migrate_all(
        self,
        tables: Optional[List[str]] = None,
        exclude_tables: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        迁移所有表

        Args:
            tables: 要迁移的表列表，None 表示全部
            exclude_tables: 要排除的表列表

        Returns:
            迁移结果汇总
        """
        # 获取表列表
        all_tables = self._get_sqlite_tables()

        # 过滤表
        if tables:
            tables_to_migrate = [t for t in all_tables if t in tables]
        else:
            tables_to_migrate = all_tables

        if exclude_tables:
            tables_to_migrate = [t for t in tables_to_migrate if t not in exclude_tables]

        # 过滤系统表
        system_tables = {"sqlite_sequence", "sqlite_master"}
        tables_to_migrate = [t for t in tables_to_migrate if t not in system_tables]

        logger.info(f"Tables to migrate: {tables_to_migrate}")

        # 执行迁移
        results = {
            "total_tables": len(tables_to_migrate),
            "successful": 0,
            "failed": 0,
            "total_rows": 0,
            "tables": {},
        }

        for table_name in tables_to_migrate:
            result = self.migrate_table(table_name)
            results["tables"][table_name] = result

            if result["success"]:
                results["successful"] += 1
                results["total_rows"] += result["rows_migrated"]
            else:
                results["failed"] += 1

        return results

    def create_indexes(self) -> None:
        """创建额外的 PostgreSQL 优化索引"""
        index_definitions = [
            # 项目表索引
            "CREATE INDEX IF NOT EXISTS idx_projects_name ON projects(name)",
            "CREATE INDEX IF NOT EXISTS idx_projects_created_at ON projects(created_at)",

            # 案例表索引
            "CREATE INDEX IF NOT EXISTS idx_cases_project_id ON cases(project_id)",
            "CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status)",
            "CREATE INDEX IF NOT EXISTS idx_cases_created_at ON cases(created_at)",

            # 工件表索引
            "CREATE INDEX IF NOT EXISTS idx_artifacts_case_id ON artifacts(case_id)",
            "CREATE INDEX IF NOT EXISTS idx_artifacts_type ON artifacts(artifact_type)",
            "CREATE INDEX IF NOT EXISTS idx_artifacts_status ON artifacts(status)",

            # 事件表索引
            "CREATE INDEX IF NOT EXISTS idx_events_case_id ON case_events(case_id)",
            "CREATE INDEX IF NOT EXISTS idx_events_type ON case_events(event_type)",
            "CREATE INDEX IF NOT EXISTS idx_events_created_at ON case_events(created_at)",
        ]

        with self.postgres_engine.begin() as conn:
            for index_sql in index_definitions:
                try:
                    conn.execute(text(index_sql))
                except Exception as e:
                    logger.warning(f"Failed to create index: {e}")

            conn.commit()

    def validate_migration(self) -> Dict[str, Any]:
        """验证迁移结果"""
        validation = {
            "sqlite_tables": len(self._get_sqlite_tables()),
            "postgres_tables": 0,
            "row_counts": {},
            "mismatches": [],
        }

        # 获取 PostgreSQL 表
        postgres_inspector = inspect(self.postgres_engine)
        validation["postgres_tables"] = len(postgres_inspector.get_table_names())

        # 比较行数
        sqlite_session = Session(bind=self.sqlite_engine)
        postgres_session = Session(bind=self.postgres_engine)

        try:
            for table in self._get_sqlite_tables():
                # SQLite 行数
                sqlite_count = sqlite_session.execute(
                    text(f"SELECT COUNT(*) FROM {table}")
                ).fetchone()[0]

                # PostgreSQL 行数
                try:
                    postgres_count = postgres_session.execute(
                        text(f"SELECT COUNT(*) FROM {table}")
                    ).fetchone()[0]

                    validation["row_counts"][table] = {
                        "sqlite": sqlite_count,
                        "postgres": postgres_count,
                    }

                    if sqlite_count != postgres_count:
                        validation["mismatches"].append({
                            "table": table,
                            "sqlite": sqlite_count,
                            "postgres": postgres_count,
                        })

                except Exception:
                    pass  # 表可能不存在

        finally:
            sqlite_session.close()
            postgres_session.close()

        validation["valid"] = len(validation["mismatches"]) == 0

        return validation

    def close(self) -> None:
        """关闭数据库连接"""
        self.sqlite_engine.dispose()
        self.postgres_engine.dispose()


async def migrate_to_postgresql(
    sqlite_path: str | Path,
    postgres_url: str,
    batch_size: int = 1000,
    drop_existing: bool = False,
    create_indexes: bool = True,
    validate: bool = True,
) -> Dict[str, Any]:
    """
    执行 SQLite 到 PostgreSQL 的迁移

    Args:
        sqlite_path: SQLite 数据库路径
        postgres_url: PostgreSQL 连接 URL
        batch_size: 批量处理大小
        drop_existing: 是否删除现有表
        create_indexes: 是否创建优化索引
        validate: 是否验证迁移结果

    Returns:
        迁移结果

    Example:
        result = await migrate_to_postgresql(
            sqlite_path="workspace/cfd_ai_workbench.db",
            postgres_url="postgresql://user:pass@localhost:5432/cfd_ai",
        )
    """
    migrator = PostgreSQLMigrator(
        sqlite_path=sqlite_path,
        postgres_url=postgres_url,
        batch_size=batch_size,
        drop_existing=drop_existing,
    )

    try:
        # 执行迁移
        results = migrator.migrate_all()

        # 创建索引
        if create_indexes:
            logger.info("Creating PostgreSQL indexes...")
            migrator.create_indexes()

        # 验证
        if validate:
            logger.info("Validating migration...")
            validation = migrator.validate_migration()
            results["validation"] = validation

        return results

    finally:
        migrator.close()


def get_postgresql_url(
    host: str = "localhost",
    port: int = 5432,
    database: str = "cfd_ai",
    user: str = "postgres",
    password: str = "",
) -> str:
    """
    构建 PostgreSQL 连接 URL

    Args:
        host: 主机地址
        port: 端口
        database: 数据库名
        user: 用户名
        password: 密码

    Returns:
        PostgreSQL URL
    """
    if password:
        return f"postgresql://{user}:{password}@{host}:{port}/{database}"
    return f"postgresql://{user}@{host}:{port}/{database}"
