from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import require_roles
from app.models import ArticleTranslation, TranslationError, User
from app.schemas import TranslationErrorOut

router = APIRouter(prefix="/api/admin/translation-errors", tags=["translation-errors"])


def serialize_error(item: TranslationError) -> TranslationErrorOut:
    translation = item.translation
    article = translation.article if translation else None
    return TranslationErrorOut(
        id=item.id,
        article_id=article.id if article else 0,
        article_title=article.title if article else "",
        locale=translation.locale if translation else "",
        source=item.source,
        error_type=item.error_type,
        original_span=item.original_span,
        corrected_span=item.corrected_span or "",
        note=item.note or "",
        reviewer_name=item.reviewer.display_name if item.reviewer else None,
        created_at=item.created_at,
    )


@router.get("", response_model=list[TranslationErrorOut])
def list_translation_errors(
    locale: str | None = None,
    error_type: str | None = None,
    article_id: int | None = None,
    source: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "reviewer")),
):
    query = db.query(TranslationError).options(
        joinedload(TranslationError.reviewer),
        joinedload(TranslationError.translation).joinedload(ArticleTranslation.article),
    )
    if locale:
        query = query.filter(TranslationError.translation.has(ArticleTranslation.locale == locale))
    if error_type:
        query = query.filter(TranslationError.error_type == error_type)
    if source:
        query = query.filter(TranslationError.source == source)
    if article_id:
        query = query.filter(TranslationError.translation.has(ArticleTranslation.article_id == article_id))
    if user.role != "admin":
        query = query.filter(
            or_(
                TranslationError.translation.has(
                    ArticleTranslation.locale == (user.locale_expertise or "")
                ),
                TranslationError.reviewer_id == user.id,
            )
        )
    rows = query.order_by(TranslationError.created_at.desc()).limit(200).all()
    return [serialize_error(item) for item in rows]
