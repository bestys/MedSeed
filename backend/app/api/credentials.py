from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import require_roles
from app.models import User, UserCredential
from app.schemas import CredentialOut, CredentialUpdate
from app.services.credentials import (
    collect_uploads,
    delete_stored_file,
    resolve_stored_path,
    save_upload,
    validate_credential_type,
)

router = APIRouter(prefix="/api/admin/credentials", tags=["credentials"])


def to_out(item: UserCredential) -> CredentialOut:
    user = item.user
    return CredentialOut(
        id=item.id,
        user_id=item.user_id,
        username=user.username if user else "",
        display_name=user.display_name if user else "",
        credential_type=item.credential_type,
        original_filename=item.original_filename,
        mime_type=item.mime_type,
        file_size=item.file_size,
        note=item.note or "",
        review_status=item.review_status,
        review_comment=item.review_comment or "",
        created_at=item.created_at,
        reviewed_at=item.reviewed_at,
    )


@router.get("", response_model=list[CredentialOut])
def list_credentials(
    q: str | None = None,
    user_id: int | None = None,
    review_status: str | None = None,
    credential_type: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    query = db.query(UserCredential).options(joinedload(UserCredential.user))
    if user_id:
        query = query.filter(UserCredential.user_id == user_id)
    if review_status:
        query = query.filter(UserCredential.review_status == review_status)
    if credential_type:
        query = query.filter(UserCredential.credential_type == credential_type)
    if q:
        like = f"%{q}%"
        query = query.join(User, User.id == UserCredential.user_id).filter(
            (User.username.like(like))
            | (User.display_name.like(like))
            | (UserCredential.original_filename.like(like))
        )
    return [to_out(item) for item in query.order_by(UserCredential.id.desc()).all()]


@router.get("/{credential_id}/file")
def download_credential(
    credential_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    item = db.get(UserCredential, credential_id)
    if item is None:
        raise HTTPException(status_code=404, detail="资质不存在")
    path = resolve_stored_path(item.user_id, item.stored_filename)
    return FileResponse(
        path,
        media_type=item.mime_type,
        filename=item.original_filename,
    )


@router.patch("/{credential_id}", response_model=CredentialOut)
def update_credential(
    credential_id: int,
    payload: CredentialUpdate,
    db: Session = Depends(get_db),
    current: User = Depends(require_roles("admin")),
):
    item = db.get(UserCredential, credential_id)
    if item is None:
        raise HTTPException(status_code=404, detail="资质不存在")
    data = payload.model_dump(exclude_unset=True)
    if "review_status" in data:
        item.review_status = data["review_status"]
        item.reviewed_by_id = current.id
        item.reviewed_at = datetime.utcnow()
    if "review_comment" in data:
        item.review_comment = data["review_comment"] or ""
    if "credential_type" in data and data["credential_type"]:
        item.credential_type = data["credential_type"]
    if "note" in data:
        item.note = data["note"] or ""
    db.commit()
    db.refresh(item)
    item.user = db.get(User, item.user_id)
    return to_out(item)


@router.delete("/{credential_id}")
def delete_credential(
    credential_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    item = db.get(UserCredential, credential_id)
    if item is None:
        raise HTTPException(status_code=404, detail="资质不存在")
    delete_stored_file(item.user_id, item.stored_filename)
    db.delete(item)
    db.commit()
    return {"ok": True}


upload_router = APIRouter(prefix="/api/admin/users", tags=["credentials"])


@upload_router.post("/{user_id}/credentials", response_model=list[CredentialOut])
def upload_user_credentials(
    user_id: int,
    credential_type: str = Form("pharmacist_license"),
    note: str = Form(""),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    uploads = collect_uploads(files, required=True)
    kind = validate_credential_type(credential_type)
    created: list[UserCredential] = []
    for upload in uploads:
        original, stored, mime, size = save_upload(user.id, upload)
        item = UserCredential(
            user_id=user.id,
            credential_type=kind,
            original_filename=original,
            stored_filename=stored,
            mime_type=mime,
            file_size=size,
            note=note or "",
            review_status="verified",
        )
        db.add(item)
        created.append(item)
    db.commit()
    for item in created:
        db.refresh(item)
        item.user = user
    return [to_out(item) for item in created]
