from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.database import utcnow
from app.models import User, UserSession

SESSION_TIMEOUT_MINUTES = 15


def _duration_seconds(session: UserSession, ended_at: datetime) -> int:
    start = session.login_at or ended_at
    return max(0, int((ended_at - start).total_seconds()))


def close_session(session: UserSession, reason: str, ended_at: datetime | None = None) -> UserSession:
    if session.ended_reason:
        return session
    now = ended_at or utcnow()
    session.logout_at = now
    session.last_seen_at = now
    session.duration_seconds = _duration_seconds(session, now)
    session.ended_reason = reason
    return session


def expire_stale_sessions(db: Session, user_id: int | None = None) -> int:
    cutoff = utcnow() - timedelta(minutes=SESSION_TIMEOUT_MINUTES)
    query = db.query(UserSession).filter(
        UserSession.ended_reason.is_(None),
        UserSession.last_seen_at < cutoff,
    )
    if user_id is not None:
        query = query.filter(UserSession.user_id == user_id)
    closed = 0
    for row in query.all():
        close_session(row, "timeout")
        closed += 1
    return closed


def start_session(db: Session, user: User) -> UserSession:
    expire_stale_sessions(db, user.id)
    now = utcnow()
    session = UserSession(
        user_id=user.id,
        login_at=now,
        last_seen_at=now,
        duration_seconds=0,
        article_view_count=0,
    )
    db.add(session)
    db.flush()
    return session


def touch_session(db: Session, session_id: int | None, user_id: int) -> UserSession | None:
    expire_stale_sessions(db, user_id)
    if session_id is None:
        return None
    session = db.get(UserSession, session_id)
    if session is None or session.user_id != user_id or session.ended_reason:
        return None
    session.last_seen_at = utcnow()
    session.duration_seconds = _duration_seconds(session, session.last_seen_at)
    return session


def get_open_session(db: Session, session_id: int | None, user_id: int) -> UserSession | None:
    expire_stale_sessions(db, user_id)
    if session_id is None:
        return None
    session = db.get(UserSession, session_id)
    if session is None or session.user_id != user_id or session.ended_reason:
        return None
    return session
