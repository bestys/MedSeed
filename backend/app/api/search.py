from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.articles import excerpt, localized_fields
from app.config import is_production
from app.database import get_db
from app.deps import get_current_user, get_current_user_optional, require_roles
from app.models import Article, DrugAlias, SearchHistory, SearchLog, Theme, User
from app.schemas import HotSearchItem, SearchHistoryItem, SearchResponse, SearchResultItem, UnmetItem
from app.api.themes import find_theme_for_query, serialize_theme
from app.services import search_index

router = APIRouter(prefix="/api/search", tags=["search"])


HISTORY_LIMIT = 10


def remember_search(db: Session, user: User, query: str) -> None:
    existing = (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == user.id, SearchHistory.query == query)
        .all()
    )
    for row in existing:
        db.delete(row)
    db.flush()
    db.add(SearchHistory(user_id=user.id, query=query))
    db.flush()
    rows = (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == user.id)
        .order_by(SearchHistory.created_at.desc(), SearchHistory.id.desc())
        .all()
    )
    for row in rows[HISTORY_LIMIT:]:
        db.delete(row)


def related_terms(db: Session, query: str) -> set[str]:
    text = query.strip()
    folded = text.casefold()
    grouped: dict[str, set[str]] = {}
    for row in db.query(DrugAlias).all():
        grouped.setdefault(row.generic_name, set()).add(row.alias)
    terms = {text}
    for generic, aliases in grouped.items():
        names = {generic, *aliases}
        if any(name and name.casefold() in folded for name in names):
            terms.add(generic)
            terms.update(aliases)
    return {term for term in terms if term}


def match_articles(db: Session, q: str, locale: str, viewer: User | None = None) -> list[Article]:
    terms = related_terms(db, q)
    articles = (
        db.query(Article)
        .options(joinedload(Article.translations), joinedload(Article.author), joinedload(Article.theme))
        .filter(Article.status == "published")
        .order_by(Article.published_at.desc(), Article.id.desc())
        .all()
    )
    matched = []
    for article in articles:
        title, body, _, _ = localized_fields(article, locale, viewer)
        haystack = "\n".join(
            [article.title or "", article.body or "", title or "", body or ""]
        ).casefold()
        if any(term.casefold() in haystack for term in terms):
            matched.append(article)
    return matched


def articles_from_index(db: Session, query: str, locale: str) -> list[Article] | None:
    if not search_index.index_available():
        return None
    try:
        search_index.prepare_index()
        search_index.reindex_if_needed(db)
        terms = [query]
        for term in related_terms(db, query):
            if term not in terms:
                terms.append(term)
        ids: list[int] = []
        seen: set[int] = set()
        for term in terms:
            for article_id in search_index.search_ids(term, locale):
                if article_id not in seen:
                    seen.add(article_id)
                    ids.append(article_id)
    except Exception:
        search_index.mark_down()
        return None
    if not ids:
        return []
    rows = (
        db.query(Article)
        .options(joinedload(Article.translations), joinedload(Article.author), joinedload(Article.theme))
        .filter(Article.id.in_(ids), Article.status == "published")
        .all()
    )
    by_id = {article.id: article for article in rows}
    return [by_id[article_id] for article_id in ids if article_id in by_id]


@router.get("", response_model=SearchResponse)
def search_articles(
    q: str = Query(..., min_length=1),
    locale: str = "zh",
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
):
    query = q.strip()
    indexed = articles_from_index(db, query, locale)
    if indexed is None:
        if is_production():
            raise HTTPException(status_code=503, detail="检索服务不可用")
        articles = match_articles(db, query, locale, user)
    else:
        articles = indexed
    results = []
    for article in articles:
        title, body, for_ref, tr_status = localized_fields(article, locale, user)
        results.append(
            SearchResultItem(
                article_id=article.id,
                title=title,
                description=excerpt(body, 120),
                category=article.category,
                for_reference_only=for_ref,
                translation_status=tr_status,
                published_at=article.published_at,
                view_count=article.view_count,
            )
        )
    has_results = len(results) > 0
    db.add(
        SearchLog(
            query=query,
            user_id=user.id if user else None,
            has_results=has_results,
            result_count=len(results),
        )
    )
    unmet_count = (
        db.query(func.count(SearchLog.id))
        .filter(SearchLog.query == query, SearchLog.has_results.is_(False))
        .scalar()
        or 0
    )
    if not has_results:
        unmet_count += 1
    if user is not None:
        remember_search(db, user, query)
    related = (
        db.query(Theme)
        .options(joinedload(Theme.assignee), joinedload(Theme.articles))
        .filter(Theme.status != "published")
        .order_by(Theme.search_count.desc())
        .limit(3)
        .all()
    )
    db.commit()
    return SearchResponse(
        query=query,
        has_results=has_results,
        total=len(results),
        results=results,
        related_themes=[serialize_theme(theme) for theme in related],
        unmet_count=unmet_count,
    )


@router.get("/hot", response_model=list[HotSearchItem])
def hot_searches(
    limit: int = Query(8, ge=1, le=12),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(SearchLog.query, func.count(SearchLog.id))
        .group_by(SearchLog.query)
        .order_by(func.count(SearchLog.id).desc(), SearchLog.query.asc())
        .limit(limit)
        .all()
    )
    return [HotSearchItem(query=query, count=count) for query, count in rows]


@router.get("/history", response_model=list[SearchHistoryItem])
def search_history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == user.id)
        .order_by(SearchHistory.created_at.desc(), SearchHistory.id.desc())
        .limit(HISTORY_LIMIT)
        .all()
    )
    return [SearchHistoryItem(query=row.query, created_at=row.created_at) for row in rows]


@router.delete("/history")
def clear_search_history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(SearchHistory).filter(SearchHistory.user_id == user.id).delete(synchronize_session=False)
    db.commit()
    return {"ok": True}


@router.get("/unmet", response_model=list[UnmetItem])
def unmet_searches(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "reviewer")),
):
    rows = (
        db.query(
            SearchLog.query,
            func.count(SearchLog.id),
            func.max(SearchLog.created_at),
        )
        .filter(SearchLog.has_results.is_(False))
        .group_by(SearchLog.query)
        .order_by(func.count(SearchLog.id).desc())
        .all()
    )
    items = []
    for query, count, last in rows:
        theme = find_theme_for_query(db, query)
        items.append(
            UnmetItem(
                query=query,
                count=count,
                last_searched_at=last,
                theme_id=theme.id if theme else None,
            )
        )
    return items
