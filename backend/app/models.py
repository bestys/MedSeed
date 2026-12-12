from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, utcnow

LOCALES = ("en", "bo", "ii", "qxs")
ROLES = ("user", "reviewer", "admin")
APPROVAL_STATUSES = ("pending", "approved", "rejected")
CREDENTIAL_TYPES = ("pharmacist_license", "language_certificate", "other")
CREDENTIAL_REVIEW_STATUSES = ("pending", "verified", "rejected")
ARTICLE_CATEGORIES = (
    "medication_guide",
    "disease_edu",
    "side_effect",
    "special_population",
)
THEME_STATUSES = ("unassigned", "in_progress", "published")
THEME_SOURCES = ("unmet", "hot", "manual", "trend")
ARTICLE_STATUSES = ("draft", "pending_medical", "published", "withdrawn")
DRUG_ALIAS_KINDS = ("trade", "common")
TRANSLATION_STATUSES = (
    "translating",
    "pending_review",
    "approved",
    "rejected",
    "failed",
)
SESSION_END_REASONS = ("logout", "timeout", "expire")
TRANSLATION_ERROR_SOURCES = ("diff", "manual")
TRANSLATION_ERROR_TYPES = ("mistranslation", "omission", "term", "grammar", "other")


class User(Base):
    __tablename__ = "sp_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(128))
    display_name: Mapped[str] = mapped_column(String(64))
    email: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    role: Mapped[str] = mapped_column(String(20), default="user", index=True)
    locale_expertise: Mapped[str | None] = mapped_column(String(8), nullable=True)
    requested_role: Mapped[str | None] = mapped_column(String(20), nullable=True)
    approval_status: Mapped[str] = mapped_column(String(20), default="approved", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user")
    assigned_themes: Mapped[list["Theme"]] = relationship(back_populates="assignee")
    articles: Mapped[list["Article"]] = relationship(
        back_populates="author",
        foreign_keys="Article.author_id",
    )
    credentials: Mapped[list["UserCredential"]] = relationship(
        back_populates="user",
        foreign_keys="UserCredential.user_id",
    )


class UserCredential(Base):
    __tablename__ = "sp_user_credentials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sp_users.id"), index=True)
    credential_type: Mapped[str] = mapped_column(String(32), default="pharmacist_license", index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(80))
    mime_type: Mapped[str] = mapped_column(String(80), default="application/octet-stream")
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(String(200), default="")
    review_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    review_comment: Mapped[str] = mapped_column(Text, default="")
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("sp_users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship(back_populates="credentials", foreign_keys=[user_id])
    reviewer: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_id])


class LanguageReviewerDefault(Base):
    __tablename__ = "sp_language_reviewer_defaults"

    locale: Mapped[str] = mapped_column(String(8), primary_key=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("sp_users.id"))

    reviewer: Mapped["User"] = relationship()


class SearchLog(Base):
    __tablename__ = "sp_search_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    query: Mapped[str] = mapped_column(String(200), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("sp_users.id"), nullable=True)
    has_results: Mapped[bool] = mapped_column(Boolean, default=False)
    result_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class Theme(Base):
    __tablename__ = "sp_themes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(16), default="medium", index=True)
    source: Mapped[str] = mapped_column(String(16), default="manual")
    search_count: Mapped[int] = mapped_column(Integer, default=0)
    affected_users_note: Mapped[str] = mapped_column(String(120), default="")
    assigned_to_id: Mapped[int | None] = mapped_column(ForeignKey("sp_users.id"), nullable=True)
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="unassigned", index=True)
    origin_query: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    assignee: Mapped["User | None"] = relationship(back_populates="assigned_themes")
    articles: Mapped[list["Article"]] = relationship(back_populates="theme")


class Article(Base):
    __tablename__ = "sp_articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    theme_id: Mapped[int | None] = mapped_column(ForeignKey("sp_themes.id"), nullable=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("sp_users.id"))
    category: Mapped[str] = mapped_column(String(32), default="medication_guide", index=True)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    source_locale: Mapped[str] = mapped_column(String(8), default="zh")
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    medical_reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("sp_users.id"), nullable=True)
    medical_comment: Mapped[str] = mapped_column(Text, default="")
    medical_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    withdrawn_by_id: Mapped[int | None] = mapped_column(ForeignKey("sp_users.id"), nullable=True)
    withdraw_reason: Mapped[str] = mapped_column(Text, default="")
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    theme: Mapped["Theme | None"] = relationship(back_populates="articles")
    author: Mapped["User"] = relationship(back_populates="articles", foreign_keys=[author_id])
    withdrawn_by: Mapped["User | None"] = relationship(foreign_keys=[withdrawn_by_id])
    translations: Mapped[list["ArticleTranslation"]] = relationship(
        back_populates="article", cascade="all, delete-orphan"
    )
    views: Mapped[list["ArticleView"]] = relationship(
        back_populates="article", cascade="all, delete-orphan"
    )


class ArticleTranslation(Base):
    __tablename__ = "sp_article_translations"
    __table_args__ = (UniqueConstraint("article_id", "locale", name="uq_article_locale"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("sp_articles.id"))
    locale: Mapped[str] = mapped_column(String(8), index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="translating", index=True)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("sp_users.id"), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    translated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_title: Mapped[str] = mapped_column(String(200), default="")
    ai_body: Mapped[str] = mapped_column(Text, default="")
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    source_chars: Mapped[int] = mapped_column(Integer, default=0)
    output_chars: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    article: Mapped["Article"] = relationship(back_populates="translations")
    reviewer: Mapped["User | None"] = relationship()
    errors: Mapped[list["TranslationError"]] = relationship(
        back_populates="translation", cascade="all, delete-orphan"
    )


class SearchHistory(Base):
    __tablename__ = "sp_search_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sp_users.id"), index=True)
    query: Mapped[str] = mapped_column(String(200), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    user: Mapped["User"] = relationship()


class ApprovalRecord(Base):
    __tablename__ = "sp_approval_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    translation_id: Mapped[int] = mapped_column(ForeignKey("sp_article_translations.id"))
    actor_id: Mapped[int] = mapped_column(ForeignKey("sp_users.id"))
    action: Mapped[str] = mapped_column(String(24))
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    translation: Mapped["ArticleTranslation"] = relationship()
    actor: Mapped["User"] = relationship()


class UserSession(Base):
    __tablename__ = "sp_user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sp_users.id"), index=True)
    login_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    logout_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    article_view_count: Mapped[int] = mapped_column(Integer, default=0)
    ended_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)

    user: Mapped["User"] = relationship(back_populates="sessions")
    views: Mapped[list["ArticleView"]] = relationship(back_populates="session")


class ArticleView(Base):
    __tablename__ = "sp_article_views"
    __table_args__ = (UniqueConstraint("session_id", "article_id", name="uq_session_article_view"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("sp_users.id"), nullable=True, index=True)
    session_id: Mapped[int | None] = mapped_column(ForeignKey("sp_user_sessions.id"), nullable=True, index=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("sp_articles.id"), index=True)
    locale: Mapped[str] = mapped_column(String(8), default="zh")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    article: Mapped["Article"] = relationship(back_populates="views")
    session: Mapped["UserSession | None"] = relationship(back_populates="views")


class DrugAlias(Base):
    __tablename__ = "sp_drug_aliases"
    __table_args__ = (UniqueConstraint("generic_name", "alias", name="uq_drug_alias"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    generic_name: Mapped[str] = mapped_column(String(80), index=True)
    alias: Mapped[str] = mapped_column(String(80), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="common")


class TranslationError(Base):
    __tablename__ = "sp_translation_errors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    translation_id: Mapped[int] = mapped_column(ForeignKey("sp_article_translations.id"), index=True)
    source: Mapped[str] = mapped_column(String(16), default="diff")
    error_type: Mapped[str] = mapped_column(String(24), default="other")
    original_span: Mapped[str] = mapped_column(Text, default="")
    corrected_span: Mapped[str] = mapped_column(Text, default="")
    note: Mapped[str] = mapped_column(Text, default="")
    start_offset: Mapped[int] = mapped_column(Integer, default=0)
    end_offset: Mapped[int] = mapped_column(Integer, default=0)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("sp_users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    translation: Mapped["ArticleTranslation"] = relationship(back_populates="errors")
    reviewer: Mapped["User | None"] = relationship()
