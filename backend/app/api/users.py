from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, hash_password, require_roles
from app.models import LOCALES, User
from app.schemas import (
    AdminUserCreate,
    AdminUserUpdate,
    AuthorizeUserRequest,
    ResetPasswordRequest,
    UserOut,
)

router = APIRouter(prefix="/api/admin/users", tags=["users"])


def _admin_count(db: Session) -> int:
    return db.query(User).filter(User.role == "admin", User.is_active.is_(True)).count()


@router.get("", response_model=list[UserOut])
def list_users(
    q: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    approval_status: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    query = db.query(User)
    if q:
        like = f"%{q}%"
        query = query.filter((User.username.like(like)) | (User.display_name.like(like)))
    if role:
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active.is_(is_active))
    if approval_status:
        query = query.filter(User.approval_status == approval_status)
    return query.order_by(User.id.asc()).all()


@router.post("", response_model=UserOut)
def create_user(
    payload: AdminUserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = User(
        username=payload.username,
        hashed_password=hash_password(payload.password),
        display_name=payload.display_name,
        email=payload.email,
        role=payload.role,
        locale_expertise=payload.locale_expertise,
        approval_status="approved",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    current: User = Depends(require_roles("admin")),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    data = payload.model_dump(exclude_unset=True)
    becoming_inactive = data.get("is_active") is False
    losing_admin = data.get("role") and data.get("role") != "admin" and user.role == "admin"
    if (becoming_inactive or losing_admin) and user.role == "admin" and _admin_count(db) <= 1:
        raise HTTPException(status_code=400, detail="不能停用或降级最后一个管理员")
    if becoming_inactive and user.id == current.id:
        raise HTTPException(status_code=400, detail="不能停用当前登录账号")
    for key, value in data.items():
        setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/authorize", response_model=UserOut)
def authorize_user(
    user_id: int,
    payload: AuthorizeUserRequest,
    db: Session = Depends(get_db),
    current: User = Depends(require_roles("admin")),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == current.id:
        raise HTTPException(status_code=400, detail="不能审核当前登录账号")
    if payload.action == "reject":
        user.approval_status = "rejected"
        user.is_active = False
        user.role = "user"
        db.commit()
        db.refresh(user)
        return user
    if user.approval_status not in ("pending", "rejected"):
        raise HTTPException(status_code=400, detail="该账号无需审核")
    granted_role = payload.role or user.requested_role or "user"
    if granted_role not in ("user", "reviewer", "admin"):
        raise HTTPException(status_code=400, detail="无效角色")
    if granted_role == "reviewer" and payload.locale_expertise and payload.locale_expertise not in LOCALES:
        raise HTTPException(status_code=400, detail="无效语种")
    if granted_role != "admin" and user.role == "admin" and _admin_count(db) <= 1:
        raise HTTPException(status_code=400, detail="不能停用或降级最后一个管理员")
    user.role = granted_role
    if granted_role == "reviewer":
        user.locale_expertise = payload.locale_expertise or user.locale_expertise
    else:
        user.locale_expertise = None
    user.approval_status = "approved"
    user.is_active = True
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/reset-password")
def reset_password(
    user_id: int,
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    return {"ok": True}


reviewer_router = APIRouter(prefix="/api/reviewers", tags=["users"])


@reviewer_router.get("", response_model=list[UserOut])
def list_reviewers(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return (
        db.query(User)
        .filter(
            User.role.in_(["reviewer", "admin"]),
            User.is_active.is_(True),
            User.approval_status == "approved",
        )
        .order_by(User.id.asc())
        .all()
    )
