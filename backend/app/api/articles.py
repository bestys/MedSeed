from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db, utcnow
from app.deps import (
    get_current_session_id,
    get_current_user,
    get_current_user_optional,
    is_medical_reviewer,
    require_content_author,
)
from app.models import (
    LOCALES,
    ApprovalRecord,
    Article,
    ArticleTranslation,
    ArticleView,
    TranslationError,
    User,
)
from app.schemas import (
    ArticleCreate,
    ArticleListItem,
    ArticleOut,
    ArticleUpdate,
    ArticleViewOut,
    MedicalReviewRequest,
    ReviewAction,
    ReviewerAssign,
    TranslationOut,
    WithdrawRequest,
)
from app.services.sessions import get_open_session
from app.services.translation_quality import (
    changed_spans,
    normalize_error_type,
    revision_rate,
)
from app.services.publish import (
    create_translation_rows,
    mark_theme_in_progress,
    mark_theme_published,
    run_translations,
)
from app.services.search_index import sync_article_index

router = APIRouter(prefix="/api/articles", tags=["articles"])


def translation_for(article: Article, locale: str) -> ArticleTranslation | None:
    return next((row for row in article.translations if row.locale == locale), None)


def excerpt(text: str, length: int = 80) -> str:
    text = (text or "").replace("\n", " ").strip()
    return text if len(text) <= length else text[:length] + "..."


def can_see_rejected_translation(user: User | None, article: Article, row: ArticleTranslation) -> bool:
    if user is None:
        return False
    if user.role == "admin" or user.id == article.author_id or user.id == row.reviewer_id:
        return True
    return is_medical_reviewer(user)


def localized_fields(
    article: Article, locale: str, viewer: User | None = None
) -> tuple[str, str, bool, str | None]:
    if locale == "zh" or not locale:
        return article.title, article.body, False, None
    row = translation_for(article, locale)
    if row and row.status == "rejected" and not can_see_rejected_translation(viewer, article, row):
        return "", "", False, "rejected"
    if row and row.title:
        return row.title, row.body, row.status != "approved", row.status
    return article.title, article.body, True, row.status if row else "missing"


def serialize_translations(article: Article, viewer: User | None = None) -> list[TranslationOut]:
    items = []
    for row in article.translations:
        hidden = row.status == "rejected" and not can_see_rejected_translation(viewer, article, row)
        items.append(
            TranslationOut(
                locale=row.locale,
                title="" if hidden else row.title,
                body="" if hidden else row.body,
                ai_title="" if hidden else (row.ai_title or row.title),
                ai_body="" if hidden else (row.ai_body or row.body),
                status=row.status,
                reviewer_id=row.reviewer_id,
                reviewer_name=row.reviewer.display_name if row.reviewer else None,
                error_message=None if hidden else row.error_message,
                review_comment=row.review_comment,
                for_reference_only=False if hidden else row.status != "approved",
                model=row.model,
                mode=row.mode,
                duration_ms=row.duration_ms,
            )
        )
    return items


def serialize_article(
    article: Article,
    locale: str = "zh",
    include_body: bool = True,
    viewer: User | None = None,
) -> ArticleOut:
    title, body, for_ref, tr_status = localized_fields(article, locale, viewer)
    return ArticleOut(
        id=article.id,
        theme_id=article.theme_id,
        theme_title=article.theme.title if article.theme else None,
        author_id=article.author_id,
        author_name=article.author.display_name if article.author else None,
        category=article.category,
        title=title,
        body=body if include_body else "",
        source_locale=article.source_locale,
        status=article.status,
        view_count=article.view_count,
        locale=locale or "zh",
        for_reference_only=for_ref,
        translation_status=tr_status,
        medical_comment=article.medical_comment or "",
        medical_reviewed_at=article.medical_reviewed_at,
        withdraw_reason=article.withdraw_reason or "",
        withdrawn_at=article.withdrawn_at,
        withdrawn_by_name=article.withdrawn_by.display_name if article.withdrawn_by else None,
        translations=serialize_translations(article, viewer),
        created_at=article.created_at,
        published_at=article.published_at,
    )


def serialize_list_item(article: Article, locale: str = "zh", viewer: User | None = None) -> ArticleListItem:
    title, body, for_ref, tr_status = localized_fields(article, locale, viewer)
    return ArticleListItem(
        id=article.id,
        title=title,
        category=article.category,
        status=article.status,
        theme_id=article.theme_id,
        theme_title=article.theme.title if article.theme else None,
        author_id=article.author_id,
        author_name=article.author.display_name if article.author else None,
        locale=locale or "zh",
        excerpt=excerpt(body),
        for_reference_only=for_ref,
        translation_status=tr_status,
        view_count=article.view_count,
        published_at=article.published_at,
        withdraw_reason=article.withdraw_reason or "",
        withdrawn_at=article.withdrawn_at,
        withdrawn_by_name=article.withdrawn_by.display_name if article.withdrawn_by else None,
    )


def load_article(db: Session, article_id: int) -> Article:
    article = (
        db.query(Article)
        .options(
            joinedload(Article.translations).joinedload(ArticleTranslation.reviewer),
            joinedload(Article.author),
            joinedload(Article.theme),
            joinedload(Article.withdrawn_by),
        )
        .filter(Article.id == article_id)
        .first()
    )
    if article is None:
        raise HTTPException(status_code=404, detail="文章不存在")
    return article


def can_view_article(user: User | None, article: Article) -> bool:
    if article.status == "published":
        return True
    if user is None:
        return False
    if user.role == "admin" or user.id == article.author_id:
        return True
    return article.status == "pending_medical" and is_medical_reviewer(user)


@router.get("", response_model=list[ArticleListItem])
def list_articles(
    locale: str = "zh",
    category: str | None = None,
    status: str | None = None,
    mine: bool = False,
    include_all: bool = False,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
):
    query = db.query(Article).options(
        joinedload(Article.translations),
        joinedload(Article.author),
        joinedload(Article.theme),
        joinedload(Article.withdrawn_by),
    )
    if mine:
        if user is None:
            raise HTTPException(status_code=401, detail="请先登录")
        query = query.filter(Article.author_id == user.id)
    elif include_all:
        if user is None or user.role != "admin":
            raise HTTPException(status_code=403, detail="没有权限")
    elif status == "pending_medical":
        if user is None or not is_medical_reviewer(user):
            raise HTTPException(status_code=403, detail="没有权限")
        query = query.filter(Article.status == "pending_medical")
    else:
        query = query.filter(Article.status == "published")
    if category:
        query = query.filter(Article.category == category)
    if status and status != "pending_medical":
        query = query.filter(Article.status == status)
    articles = query.order_by(Article.published_at.desc(), Article.id.desc()).all()
    return [serialize_list_item(article, locale, user) for article in articles]


@router.get("/{article_id}", response_model=ArticleOut)
def get_article(
    article_id: int,
    locale: str = "zh",
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
):
    article = load_article(db, article_id)
    if not can_view_article(user, article):
        raise HTTPException(status_code=404, detail="文章不存在")
    return serialize_article(article, locale, viewer=user)


@router.post("/{article_id}/view", response_model=ArticleViewOut)
def record_article_view(
    article_id: int,
    locale: str = "zh",
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    session_id: int | None = Depends(get_current_session_id),
):
    article = load_article(db, article_id)
    if article.status != "published":
        raise HTTPException(status_code=404, detail="文章不存在")
    session = get_open_session(db, session_id, user.id) if user else None
    if session:
        existing = (
            db.query(ArticleView)
            .filter(ArticleView.session_id == session.id, ArticleView.article_id == article.id)
            .first()
        )
        if existing:
            return ArticleViewOut(counted=False, view_count=article.view_count)
    db.add(
        ArticleView(
            user_id=user.id if user else None,
            session_id=session.id if session else None,
            article_id=article.id,
            locale=locale or "zh",
        )
    )
    article.view_count = (article.view_count or 0) + 1
    if session:
        session.article_view_count = (session.article_view_count or 0) + 1
    db.commit()
    db.refresh(article)
    return ArticleViewOut(counted=True, view_count=article.view_count)


@router.post("", response_model=ArticleOut)
def create_article(
    payload: ArticleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_content_author),
):
    article = Article(
        theme_id=payload.theme_id,
        author_id=user.id,
        category=payload.category,
        title=payload.title,
        body=payload.body,
        status="draft",
    )
    db.add(article)
    db.flush()
    mark_theme_in_progress(db, article)
    db.commit()
    return serialize_article(load_article(db, article.id), viewer=user)


@router.put("/{article_id}", response_model=ArticleOut)
def update_article(
    article_id: int,
    payload: ArticleUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_content_author),
):
    article = load_article(db, article_id)
    if user.id != article.author_id and user.role != "admin":
        raise HTTPException(status_code=403, detail="只能编辑自己的文章")
    if payload.title is not None:
        article.title = payload.title
    if payload.body is not None:
        article.body = payload.body
    if payload.category is not None:
        article.category = payload.category
    db.commit()
    return serialize_article(load_article(db, article.id), viewer=user)


@router.delete("/{article_id}")
def delete_article(
    article_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_content_author),
):
    article = load_article(db, article_id)
    if user.id != article.author_id and user.role != "admin":
        raise HTTPException(status_code=403, detail="只能删除自己的文章")
    translation_ids = [row.id for row in article.translations]
    if translation_ids:
        db.query(TranslationError).filter(TranslationError.translation_id.in_(translation_ids)).delete(
            synchronize_session=False
        )
        db.query(ApprovalRecord).filter(ApprovalRecord.translation_id.in_(translation_ids)).delete(
            synchronize_session=False
        )
    db.query(ArticleView).filter(ArticleView.article_id == article_id).delete(synchronize_session=False)
    db.delete(article)
    db.commit()
    sync_article_index(article_id)
    return {"ok": True, "id": article_id}


@router.post("/{article_id}/publish", response_model=ArticleOut)
def publish_article(
    article_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_content_author),
):
    article = load_article(db, article_id)
    if user.id != article.author_id and user.role != "admin":
        raise HTTPException(status_code=403, detail="只能发布自己的文章")
    if article.status not in ("draft",):
        raise HTTPException(status_code=400, detail="当前状态不能提交审核")
    if not article.title.strip() or not article.body.strip():
        raise HTTPException(status_code=400, detail="标题和正文不能为空")
    article.status = "pending_medical"
    article.published_at = None
    article.medical_reviewer_id = None
    article.medical_reviewed_at = None
    article.medical_comment = ""
    db.commit()
    return serialize_article(load_article(db, article.id), viewer=user)


@router.post("/{article_id}/medical-review", response_model=ArticleOut)
async def medical_review(
    article_id: int,
    payload: MedicalReviewRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not is_medical_reviewer(user):
        raise HTTPException(status_code=403, detail="没有权限")
    article = load_article(db, article_id)
    if article.status != "pending_medical":
        raise HTTPException(status_code=400, detail="当前状态不能审核")
    if user.id == article.author_id:
        raise HTTPException(status_code=403, detail="不能审核自己的文章")
    comment = (payload.comment or "").strip()
    if payload.action == "reject" and not comment:
        raise HTTPException(status_code=400, detail="请填写驳回意见")
    article.medical_reviewer_id = user.id
    article.medical_comment = comment
    article.medical_reviewed_at = utcnow()
    if payload.action == "reject":
        article.status = "draft"
        db.commit()
        return serialize_article(load_article(db, article.id), viewer=user)
    article.status = "published"
    article.published_at = utcnow()
    article.withdrawn_by_id = None
    article.withdraw_reason = ""
    article.withdrawn_at = None
    create_translation_rows(db, article, user.id)
    mark_theme_published(db, article)
    db.commit()
    await run_translations(article.id, db)
    sync_article_index(article.id)
    return serialize_article(load_article(db, article.id), viewer=user)


@router.post("/{article_id}/withdraw", response_model=ArticleOut)
def withdraw_article(
    article_id: int,
    payload: WithdrawRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="没有权限")
    article = load_article(db, article_id)
    if article.status != "published":
        raise HTTPException(status_code=400, detail="只能下架已发布文章")
    reason = payload.reason.strip()
    if not reason:
        raise HTTPException(status_code=400, detail="请填写下架原因")
    article.status = "withdrawn"
    article.withdrawn_by_id = user.id
    article.withdraw_reason = reason
    article.withdrawn_at = utcnow()
    db.commit()
    sync_article_index(article.id)
    return serialize_article(load_article(db, article.id), viewer=user)


@router.post("/{article_id}/translations/{locale}/retry", response_model=ArticleOut)
async def retry_translation(
    article_id: int,
    locale: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if locale not in LOCALES:
        raise HTTPException(status_code=400, detail="不支持的语言")
    article = load_article(db, article_id)
    if user.id != article.author_id and user.role != "admin":
        raise HTTPException(status_code=403, detail="没有权限")
    row = translation_for(article, locale)
    if row is None:
        raise HTTPException(status_code=404, detail="译文不存在")
    row.status = "translating"
    row.error_message = None
    db.commit()
    await run_translations(article.id, db)
    sync_article_index(article.id)
    return serialize_article(load_article(db, article.id), viewer=user)


@router.patch("/{article_id}/translations/{locale}/reviewer", response_model=ArticleOut)
def reassign_reviewer(
    article_id: int,
    locale: str,
    payload: ReviewerAssign,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    article = load_article(db, article_id)
    if user.id != article.author_id and user.role != "admin":
        raise HTTPException(status_code=403, detail="没有权限改派")
    reviewer = db.get(User, payload.reviewer_id)
    if reviewer is None or reviewer.role not in ("reviewer", "admin") or not reviewer.is_active:
        raise HTTPException(status_code=400, detail="审批人必须是启用的审核员或管理员")
    row = translation_for(article, locale)
    if row is None:
        raise HTTPException(status_code=404, detail="译文不存在")
    row.reviewer_id = reviewer.id
    db.add(
        ApprovalRecord(
            translation_id=row.id,
            actor_id=user.id,
            action="reassign",
            comment=f"改派给 {reviewer.display_name}",
        )
    )
    db.commit()
    return serialize_article(load_article(db, article.id), viewer=user)


@router.post("/{article_id}/translations/{locale}/approve", response_model=ArticleOut)
def approve_translation(
    article_id: int,
    locale: str,
    payload: ReviewAction,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _review(db, article_id, locale, user, "approve", payload)


@router.post("/{article_id}/translations/{locale}/reject", response_model=ArticleOut)
def reject_translation(
    article_id: int,
    locale: str,
    payload: ReviewAction,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _review(db, article_id, locale, user, "reject", payload)


def _review(
    db: Session, article_id: int, locale: str, user: User, action: str, payload: ReviewAction
) -> ArticleOut:
    article = load_article(db, article_id)
    row = translation_for(article, locale)
    if row is None:
        raise HTTPException(status_code=404, detail="译文不存在")
    if user.role != "admin":
        if row.reviewer_id != user.id:
            raise HTTPException(status_code=403, detail="不是该语言的审批人")
        if user.locale_expertise and row.locale != user.locale_expertise:
            raise HTTPException(status_code=403, detail="只能审批本人负责的语种")
    comment = payload.comment or ""
    if action == "approve":
        if not row.ai_title and row.title:
            row.ai_title = row.title
        if not row.ai_body and row.body:
            row.ai_body = row.body
        if payload.title is not None:
            row.title = payload.title.strip()
        if payload.body is not None:
            row.body = payload.body.strip()
        _record_translation_errors(db, row, user, payload)
    row.status = "approved" if action == "approve" else "rejected"
    row.reviewed_at = utcnow()
    row.review_comment = comment
    db.add(
        ApprovalRecord(
            translation_id=row.id,
            actor_id=user.id,
            action=action,
            comment=comment,
        )
    )
    db.commit()
    sync_article_index(article.id)
    return serialize_article(load_article(db, article.id), locale, viewer=user)


def _record_translation_errors(db: Session, row: ArticleTranslation, user: User, payload: ReviewAction) -> None:
    db.query(TranslationError).filter(TranslationError.translation_id == row.id).delete(
        synchronize_session=False
    )
    ai_title = row.ai_title or ""
    ai_body = row.ai_body or ""
    ranges: list[tuple[int, int]] = []
    title_spans = changed_spans(ai_title, row.title or "")
    body_spans = changed_spans(ai_body, row.body or "")
    for span in title_spans:
        db.add(
            TranslationError(
                translation_id=row.id,
                reviewer_id=user.id,
                **span,
            )
        )
        ranges.append((span["start_offset"], span["end_offset"]))
    title_len = len(ai_title)
    for span in body_spans:
        db.add(
            TranslationError(
                translation_id=row.id,
                reviewer_id=user.id,
                start_offset=span["start_offset"] + title_len,
                end_offset=span["end_offset"] + title_len,
                source=span["source"],
                error_type=span["error_type"],
                original_span=span["original_span"],
                corrected_span=span["corrected_span"],
                note=span["note"],
            )
        )
        ranges.append((span["start_offset"] + title_len, span["end_offset"] + title_len))
    for item in payload.manual_errors:
        start = item.start_offset
        end = item.end_offset or (start + len(item.original_span or ""))
        db.add(
            TranslationError(
                translation_id=row.id,
                reviewer_id=user.id,
                source="manual",
                error_type=normalize_error_type(item.error_type),
                original_span=item.original_span,
                corrected_span=item.corrected_span,
                note=item.note,
                start_offset=start,
                end_offset=end,
            )
        )
        ranges.append((start, end))
    ai_text = ai_title + ai_body
    rate = revision_rate(ai_text, ranges)
    if rate and not (payload.comment or "").strip() and not row.review_comment:
        row.review_comment = f"修订率 {round(rate * 100, 1)}%"
