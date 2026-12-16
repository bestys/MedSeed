from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import (
    create_access_token,
    get_current_session_id,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models import User, UserCredential
from app.services.sessions import close_session, get_open_session, start_session, touch_session
from app.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    TokenResponse,
    TokenUser,
    UserOut,
)
from app.services.credentials import (
    collect_uploads,
    save_upload,
    validate_credential_type,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def to_token_user(user: User) -> TokenUser:
    return TokenUser(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        role=user.role,
        locale_expertise=user.locale_expertise,
        requested_role=user.requested_role,
        approval_status=user.approval_status,
        is_active=user.is_active,
    )


def _form_text(form, key: str) -> str | None:
    value = form.get(key)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


async def _parse_register(request: Request) -> tuple[RegisterRequest, list[UploadFile], str, str]:
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        try:
            payload = RegisterRequest(
                username=_form_text(form, "username") or "",
                password=_form_text(form, "password") or "",
                display_name=_form_text(form, "display_name"),
                email=_form_text(form, "email"),
                requested_role=_form_text(form, "requested_role") or "user",
                locale_expertise=_form_text(form, "locale_expertise"),
            )
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc
        files = collect_uploads(form.getlist("files"), required=False)
        credential_type = validate_credential_type(_form_text(form, "credential_type"))
        credential_note = _form_text(form, "credential_note") or ""
        return payload, files, credential_type, credential_note
    try:
        payload = RegisterRequest.model_validate(await request.json())
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    return payload, [], "pharmacist_license", ""


def _attach_credentials(
    db: Session,
    user: User,
    files: list[UploadFile],
    credential_type: str,
    credential_note: str,
) -> None:
    for upload in files:
        original, stored, mime, size = save_upload(user.id, upload)
        db.add(
            UserCredential(
                user_id=user.id,
                credential_type=credential_type,
                original_filename=original,
                stored_filename=stored,
                mime_type=mime,
                file_size=size,
                note=credential_note,
                review_status="pending",
            )
        )


@router.post("/register", response_model=TokenResponse)
async def register(request: Request, db: Session = Depends(get_db)):
    payload, files, credential_type, credential_note = await _parse_register(request)
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    if payload.email and db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="邮箱已被使用")
    requested = payload.requested_role or "user"
    needs_review = requested != "user"
    if requested == "reviewer":
        collect_uploads(files, required=True)
    user = User(
        username=payload.username,
        hashed_password=hash_password(payload.password),
        display_name=payload.display_name or payload.username,
        email=payload.email,
        role="user",
        requested_role=requested if needs_review else None,
        locale_expertise=payload.locale_expertise if requested == "reviewer" else None,
        approval_status="pending" if needs_review else "approved",
        is_active=not needs_review,
    )
    db.add(user)
    db.flush()
    if files:
        _attach_credentials(db, user, files, credential_type, credential_note)
    db.commit()
    db.refresh(user)
    if needs_review:
        return TokenResponse(
            access_token="",
            user=to_token_user(user),
            pending_approval=True,
            message="申请已提交，请等待管理员审核资质并设定权限后再登录",
        )
    session = start_session(db, user)
    db.commit()
    db.refresh(user)
    return TokenResponse(
        access_token=create_access_token(user, session.id),
        user=to_token_user(user),
        session_id=session.id,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    if user.approval_status == "pending":
        raise HTTPException(status_code=403, detail="账号待管理员审核")
    if user.approval_status == "rejected":
        raise HTTPException(status_code=403, detail="账号申请未通过，请联系管理员")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已停用")
    user.last_login_at = datetime.utcnow()
    session = start_session(db, user)
    db.commit()
    db.refresh(user)
    return TokenResponse(
        access_token=create_access_token(user, session.id),
        user=to_token_user(user),
        session_id=session.id,
    )


@router.post("/heartbeat")
def heartbeat(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    session_id: int | None = Depends(get_current_session_id),
):
    session = touch_session(db, session_id, user.id)
    db.commit()
    if session is None:
        return {"ok": True, "session_id": session_id, "expired": True, "duration_seconds": 0, "article_view_count": 0}
    return {
        "ok": True,
        "session_id": session.id,
        "expired": False,
        "duration_seconds": session.duration_seconds,
        "article_view_count": session.article_view_count,
    }


@router.post("/logout")
def logout(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    session_id: int | None = Depends(get_current_session_id),
):
    session = get_open_session(db, session_id, user.id)
    if session:
        close_session(session, "logout")
        db.commit()
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.display_name:
        user.display_name = payload.display_name
    if payload.email is not None:
        exists = (
            db.query(User)
            .filter(User.email == payload.email, User.id != user.id)
            .first()
        )
        if payload.email and exists:
            raise HTTPException(status_code=400, detail="邮箱已被使用")
        user.email = payload.email or None
    db.commit()
    db.refresh(user)
    return user


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.old_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="原密码不正确")
    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    return {"ok": True}
