from collections.abc import Generator
from datetime import datetime

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def ensure_database() -> None:
    admin_url = (
        f"mysql+pymysql://{settings.mysql_user}:{settings.mysql_password}"
        f"@{settings.mysql_host}:{settings.mysql_port}/?charset=utf8mb4"
    )
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(
            text(
                f"CREATE DATABASE IF NOT EXISTS `{settings.mysql_database}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        )
    admin_engine.dispose()


def _table_columns(conn, table: str) -> set[str]:
    return {row[0] for row in conn.execute(text(f"SHOW COLUMNS FROM {table}")).fetchall()}


def _add_missing_columns(conn, table: str, columns: list[tuple[str, str]]) -> None:
    existing = _table_columns(conn, table)
    for name, ddl in columns:
        if name not in existing:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {ddl}"))


def ensure_schema() -> None:
    with engine.begin() as conn:
        _add_missing_columns(
            conn,
            "sp_users",
            [
                ("requested_role", "requested_role VARCHAR(20) NULL"),
                (
                    "approval_status",
                    "approval_status VARCHAR(20) NOT NULL DEFAULT 'approved'",
                ),
            ],
        )
        _add_missing_columns(
            conn,
            "sp_articles",
            [
                ("medical_reviewer_id", "medical_reviewer_id INT NULL"),
                ("medical_comment", "medical_comment TEXT NULL"),
                ("medical_reviewed_at", "medical_reviewed_at DATETIME NULL"),
                ("withdrawn_by_id", "withdrawn_by_id INT NULL"),
                ("withdraw_reason", "withdraw_reason TEXT NULL"),
                ("withdrawn_at", "withdrawn_at DATETIME NULL"),
            ],
        )
        _add_missing_columns(
            conn,
            "sp_article_translations",
            [
                ("ai_title", "ai_title VARCHAR(200) NOT NULL DEFAULT ''"),
                ("ai_body", "ai_body TEXT NULL"),
                ("model", "model VARCHAR(120) NULL"),
                ("mode", "mode VARCHAR(20) NULL"),
                ("source_chars", "source_chars INT NOT NULL DEFAULT 0"),
                ("output_chars", "output_chars INT NOT NULL DEFAULT 0"),
                ("duration_ms", "duration_ms INT NULL"),
                ("retry_count", "retry_count INT NOT NULL DEFAULT 0"),
                ("started_at", "started_at DATETIME NULL"),
            ],
        )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def utcnow() -> datetime:
    return datetime.utcnow()
