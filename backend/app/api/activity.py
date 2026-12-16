from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import require_roles
from app.models import ArticleView, User, UserSession
from app.schemas import SessionOut, SessionViewOut
from app.services.sessions import expire_stale_sessions

router = APIRouter(prefix="/api/admin/sessions", tags=["activity"])


def serialize_session(session: UserSession, include_views: bool = False) -> SessionOut:
    views = []
    if include_views:
        for item in sorted(session.views, key=lambda row: row.created_at or row.id):
            views.append(
                SessionViewOut(
                    article_id=item.article_id,
                    title=item.article.title if item.article else "",
                    locale=item.locale,
                    created_at=item.created_at,
                )
            )
    return SessionOut(
        id=session.id,
        user_id=session.user_id,
        username=session.user.username if session.user else "",
        display_name=session.user.display_name if session.user else "",
        login_at=session.login_at,
        logout_at=session.logout_at,
        last_seen_at=session.last_seen_at,
        duration_seconds=session.duration_seconds,
        article_view_count=session.article_view_count,
        ended_reason=session.ended_reason,
        is_open=session.ended_reason is None,
        views=views,
    )


@router.get("", response_model=list[SessionOut])
def list_sessions(
    user_id: int | None = None,
    limit: int = 50,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    expire_stale_sessions(db)
    db.commit()
    query = db.query(UserSession).options(joinedload(UserSession.user)).order_by(
        UserSession.login_at.desc()
    )
    if user_id:
        query = query.filter(UserSession.user_id == user_id)
    return [serialize_session(row) for row in query.limit(min(limit, 200)).all()]


@router.get("/{session_id}", response_model=SessionOut)
def session_detail(
    session_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    expire_stale_sessions(db)
    db.commit()
    session = (
        db.query(UserSession)
        .options(
            joinedload(UserSession.user),
            joinedload(UserSession.views).joinedload(ArticleView.article),
        )
        .filter(UserSession.id == session_id)
        .first()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return serialize_session(session, include_views=True)
