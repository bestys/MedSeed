from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app.config import settings
from app.models import CREDENTIAL_TYPES

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
}
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_FILES = 5


def credentials_root() -> Path:
    path = settings.upload_dir / "credentials"
    path.mkdir(parents=True, exist_ok=True)
    return path


def validate_credential_type(value: str | None) -> str:
    credential_type = value or "pharmacist_license"
    if credential_type not in CREDENTIAL_TYPES:
        raise HTTPException(status_code=400, detail="无效资质类型")
    return credential_type


def _extension(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def save_upload(user_id: int, upload: UploadFile) -> tuple[str, str, str, int]:
    original = Path(upload.filename or "credential").name
    ext = _extension(original)
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="仅支持 PDF、JPG、PNG、WebP 资质文件")
    mime = (upload.content_type or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=400, detail="文件类型不受支持")
    if not mime:
        mime = {
            ".pdf": "application/pdf",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
        }[ext]
    data = upload.file.read()
    if not data:
        raise HTTPException(status_code=400, detail="资质文件不能为空")
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="单个资质文件不能超过 8MB")
    stored = f"{uuid4().hex}{ext}"
    dest = credentials_root() / str(user_id)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / stored).write_bytes(data)
    return original, stored, mime, len(data)


def resolve_stored_path(user_id: int, stored_filename: str) -> Path:
    safe_name = Path(stored_filename).name
    path = (credentials_root() / str(user_id) / safe_name).resolve()
    root = credentials_root().resolve()
    if path != root and root not in path.parents:
        raise HTTPException(status_code=404, detail="资质文件不存在")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="资质文件不存在")
    return path


def delete_stored_file(user_id: int, stored_filename: str) -> None:
    try:
        resolve_stored_path(user_id, stored_filename).unlink(missing_ok=True)
    except HTTPException:
        return


def collect_uploads(files: list[UploadFile] | None, required: bool) -> list[UploadFile]:
    uploads = [item for item in (files or []) if getattr(item, "filename", None)]
    if required and not uploads:
        raise HTTPException(status_code=400, detail="药师/语言审批人注册需上传资质文件")
    if len(uploads) > MAX_FILES:
        raise HTTPException(status_code=400, detail=f"一次最多上传 {MAX_FILES} 个资质文件")
    return uploads
