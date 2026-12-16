from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import require_roles
from app.models import LOCALES, LanguageReviewerDefault, User
from app.schemas import ReviewerDefaultOut, ReviewerDefaultUpdate

router = APIRouter(prefix="/api/settings/reviewer-defaults", tags=["settings"])


@router.get("", response_model=list[ReviewerDefaultOut])
def list_defaults(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    rows = db.query(LanguageReviewerDefault).options(joinedload(LanguageReviewerDefault.reviewer)).all()
    mapping = {row.locale: row for row in rows}
    result = []
    for locale in LOCALES:
        row = mapping.get(locale)
        result.append(
            ReviewerDefaultOut(
                locale=locale,
                reviewer_id=row.reviewer_id if row else 0,
                reviewer_name=row.reviewer.display_name if row and row.reviewer else None,
            )
        )
    return result


@router.put("/{locale}", response_model=ReviewerDefaultOut)
def update_default(
    locale: str,
    payload: ReviewerDefaultUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    if locale not in LOCALES:
        raise HTTPException(status_code=400, detail="不支持的语言")
    reviewer = db.get(User, payload.reviewer_id)
    if reviewer is None or reviewer.role not in ("reviewer", "admin"):
        raise HTTPException(status_code=400, detail="审批人无效")
    row = db.get(LanguageReviewerDefault, locale)
    if row is None:
        row = LanguageReviewerDefault(locale=locale, reviewer_id=reviewer.id)
        db.add(row)
    else:
        row.reviewer_id = reviewer.id
    db.commit()
    db.refresh(row)
    return ReviewerDefaultOut(
        locale=locale,
        reviewer_id=row.reviewer_id,
        reviewer_name=reviewer.display_name,
    )
