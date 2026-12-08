from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.api.articles import serialize_article
from app.database import get_db
from app.deps import get_current_user
from app.models import Article, ArticleTranslation, User
from app.schemas import ArticleOut

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


def _visible_translations(user: User, translations: list) -> list:
    pending = [item for item in translations if item.status == "pending_review"]
    if user.role == "admin":
        return pending
    scoped = [item for item in pending if item.reviewer_id == user.id]
    if user.locale_expertise:
        scoped = [item for item in scoped if item.locale == user.locale_expertise]
    return scoped


@router.get("/inbox", response_model=list[ArticleOut])
def inbox(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = (
        db.query(Article)
        .join(ArticleTranslation)
        .options(
            joinedload(Article.translations).joinedload(ArticleTranslation.reviewer),
            joinedload(Article.author),
            joinedload(Article.theme),
        )
        .filter(Article.status == "published", ArticleTranslation.status == "pending_review")
    )
    if user.role != "admin":
        query = query.filter(ArticleTranslation.reviewer_id == user.id)
        if user.locale_expertise:
            query = query.filter(ArticleTranslation.locale == user.locale_expertise)
    articles = query.distinct().all()
    locale = user.locale_expertise or "zh"
    results = []
    for article in articles:
        payload = serialize_article(article, locale, viewer=user)
        payload.translations = _visible_translations(user, payload.translations)
        if payload.translations:
            results.append(payload)
    return results
