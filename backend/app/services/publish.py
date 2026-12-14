from datetime import datetime
import asyncio

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import (
    LOCALES,
    ApprovalRecord,
    Article,
    ArticleTranslation,
    LanguageReviewerDefault,
    Theme,
)
from app.database import utcnow
from app.services.translator import run_translation


def require_default_reviewers(db: Session) -> dict[str, int]:
    rows = db.query(LanguageReviewerDefault).all()
    mapping = {row.locale: row.reviewer_id for row in rows}
    missing = [locale for locale in LOCALES if locale not in mapping]
    if missing:
        raise HTTPException(status_code=400, detail=f"缺少默认审批人：{', '.join(missing)}")
    return mapping


def create_translation_rows(db: Session, article: Article, actor_id: int) -> list[ArticleTranslation]:
    mapping = require_default_reviewers(db)
    created: list[ArticleTranslation] = []
    for locale in LOCALES:
        existing = (
            db.query(ArticleTranslation)
            .filter(ArticleTranslation.article_id == article.id, ArticleTranslation.locale == locale)
            .first()
        )
        if existing:
            existing.status = "translating"
            existing.error_message = None
            existing.reviewer_id = existing.reviewer_id or mapping[locale]
            created.append(existing)
            continue
        row = ArticleTranslation(
            article_id=article.id,
            locale=locale,
            title="",
            body="",
            status="translating",
            reviewer_id=mapping[locale],
        )
        db.add(row)
        db.flush()
        db.add(
            ApprovalRecord(
                translation_id=row.id,
                actor_id=actor_id,
                action="assign",
                comment="发布时按语言默认审批人自动分配",
            )
        )
        created.append(row)
    return created


async def run_translations(article_id: int, db: Session | None = None) -> None:
    close = False
    if db is None:
        from app.database import SessionLocal

        db = SessionLocal()
        close = True
    try:
        article = db.get(Article, article_id)
        if article is None:
            return
        rows = (
            db.query(ArticleTranslation)
            .filter(
                ArticleTranslation.article_id == article_id,
                ArticleTranslation.status.in_(["translating", "failed"]),
            )
            .all()
        )
        if not rows:
            return
        source_title = article.title
        source_body = article.body
        source_chars = len(source_title or "") + len(source_body or "")

        async def translate_one(row_id: int, locale: str):
            started_at = utcnow()
            try:
                run = await run_translation(source_title, source_body, locale)
                return row_id, run, None, started_at
            except Exception as exc:  # noqa: BLE001
                return row_id, None, str(exc), started_at

        results = await asyncio.gather(
            *[translate_one(row.id, row.locale) for row in rows]
        )
        by_id = {row.id: row for row in rows}
        for row_id, run, error, started_at in results:
            row = by_id[row_id]
            row.started_at = started_at
            row.source_chars = source_chars
            if run is not None:
                row.model = run.model
                row.mode = run.mode
                row.duration_ms = run.duration_ms
                row.retry_count = run.retry_count
            if error or run is None or not (run.title or "").strip() or not (run.body or "").strip():
                row.status = "failed"
                row.error_message = error or "译文缺少标题或正文"
                row.title = ""
                row.body = ""
                row.ai_title = ""
                row.ai_body = ""
                continue
            title = run.title.strip()
            body = run.body.strip()
            row.title = title
            row.body = body
            row.ai_title = title
            row.ai_body = body
            row.output_chars = len(title) + len(body)
            row.status = "pending_review"
            row.translated_at = datetime.utcnow()
            row.error_message = None
        db.commit()
    finally:
        if close:
            db.close()


def mark_theme_published(db: Session, article: Article) -> None:
    if not article.theme_id:
        return
    theme = db.get(Theme, article.theme_id)
    if theme:
        theme.status = "published"


def mark_theme_in_progress(db: Session, article: Article) -> None:
    if not article.theme_id:
        return
    theme = db.get(Theme, article.theme_id)
    if theme and theme.status == "unassigned":
        theme.status = "in_progress"
        if article.author_id and not theme.assigned_to_id:
            theme.assigned_to_id = article.author_id
