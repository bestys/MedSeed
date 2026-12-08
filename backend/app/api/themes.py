from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, Session

from app.database import get_db
from app.deps import get_current_user, require_content_author, require_roles
from app.models import Article, SearchLog, Theme, User
from app.schemas import ThemeCreate, ThemeFromUnmet, ThemeOut

router = APIRouter(prefix="/api/themes", tags=["themes"])


def serialize_theme(theme: Theme) -> ThemeOut:
    article_id = None
    if theme.articles:
        published = next((a for a in theme.articles if a.status == "published"), None)
        draft = next((a for a in theme.articles if a.status == "draft"), None)
        article_id = (published or draft or theme.articles[0]).id
    return ThemeOut(
        id=theme.id,
        title=theme.title,
        description=theme.description,
        priority=theme.priority,
        source=theme.source,
        search_count=theme.search_count,
        affected_users_note=theme.affected_users_note,
        assigned_to_id=theme.assigned_to_id,
        assigned_to_name=theme.assignee.display_name if theme.assignee else None,
        deadline=theme.deadline,
        status=theme.status,
        origin_query=theme.origin_query,
        article_id=article_id,
        created_at=theme.created_at,
    )


def load_theme(db: Session, theme_id: int) -> Theme | None:
    return (
        db.query(Theme)
        .options(joinedload(Theme.assignee), joinedload(Theme.articles))
        .filter(Theme.id == theme_id)
        .first()
    )


def find_theme_for_query(db: Session, query: str) -> Theme | None:
    query = (query or "").strip()
    if not query:
        return None
    rows = (
        db.query(Theme)
        .filter(or_(Theme.origin_query == query, Theme.title == query))
        .order_by(Theme.id.desc())
        .all()
    )
    if not rows:
        return None
    return next((item for item in rows if item.status != "published"), rows[0])


def ensure_theme_from_query(
    db: Session,
    query: str,
    *,
    count: int = 0,
    priority: str = "high",
) -> Theme:
    query = (query or "").strip()
    theme = find_theme_for_query(db, query)
    if theme is None:
        theme = Theme(
            title=query,
            description=f"由未满足搜索「{query}」生成",
            priority=priority,
            source="unmet",
            origin_query=query,
            search_count=count,
            affected_users_note=f"已有{count}次未满足搜索" if count else "待评估",
            deadline=date.today(),
            status="unassigned",
        )
        db.add(theme)
        db.flush()
        return theme
    if theme.status == "published":
        return theme
    if count and count > (theme.search_count or 0):
        theme.search_count = count
    if count:
        theme.affected_users_note = f"已有{count}次未满足搜索"
    if priority:
        theme.priority = priority
    return theme


@router.get("", response_model=list[ThemeOut])
def list_themes(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    themes = (
        db.query(Theme)
        .options(joinedload(Theme.assignee), joinedload(Theme.articles))
        .order_by(Theme.id.desc())
        .all()
    )
    return [serialize_theme(theme) for theme in themes]


@router.post("", response_model=ThemeOut)
def create_theme(
    payload: ThemeCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    theme = Theme(
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        source=payload.source,
        search_count=payload.search_count,
        affected_users_note=payload.affected_users_note,
        assigned_to_id=payload.assigned_to_id,
        deadline=payload.deadline,
        origin_query=payload.origin_query,
        status="in_progress" if payload.assigned_to_id else "unassigned",
    )
    db.add(theme)
    db.commit()
    loaded = load_theme(db, theme.id)
    return serialize_theme(loaded or theme)


@router.post("/from-unmet", response_model=ThemeOut)
def create_from_unmet(
    payload: ThemeFromUnmet,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "reviewer")),
):
    count = (
        db.query(func.count(SearchLog.id))
        .filter(SearchLog.query == payload.query, SearchLog.has_results.is_(False))
        .scalar()
        or 0
    )
    theme = ensure_theme_from_query(
        db, payload.query, count=count, priority=payload.priority or "high"
    )
    if payload.affected_users_note:
        theme.affected_users_note = payload.affected_users_note
    db.commit()
    loaded = load_theme(db, theme.id)
    return serialize_theme(loaded or theme)


@router.post("/{theme_id}/claim", response_model=ThemeOut)
def claim_theme(
    theme_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_content_author),
):
    theme = db.get(Theme, theme_id)
    if theme is None:
        raise HTTPException(status_code=404, detail="主题不存在")
    theme.assigned_to_id = user.id
    if theme.status == "unassigned":
        theme.status = "in_progress"
    db.commit()
    db.refresh(theme)
    return serialize_theme(theme)


@router.post("/{theme_id}/start-creation")
def start_creation(
    theme_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_content_author),
):
    theme = db.get(Theme, theme_id)
    if theme is None:
        raise HTTPException(status_code=404, detail="主题不存在")
    article = next((a for a in theme.articles if a.status == "draft"), None)
    if article is None:
        article = next((a for a in theme.articles), None)
    if article is None:
        article = Article(
            theme_id=theme.id,
            author_id=user.id,
            category="medication_guide",
            title=theme.title,
            body=theme.description or "",
            status="draft",
        )
        db.add(article)
    if theme.status != "published":
        theme.status = "in_progress"
        theme.assigned_to_id = theme.assigned_to_id or user.id
    db.commit()
    db.refresh(article)
    return {"article_id": article.id, "theme_id": theme.id}


@router.delete("/{theme_id}")
def delete_theme(
    theme_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "reviewer")),
):
    theme = db.get(Theme, theme_id)
    if theme is None:
        raise HTTPException(status_code=404, detail="主题不存在")
    for article in db.query(Article).filter(Article.theme_id == theme_id).all():
        article.theme_id = None
    db.delete(theme)
    db.commit()
    return {"ok": True, "id": theme_id}
