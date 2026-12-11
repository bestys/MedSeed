from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.models import (
    ARTICLE_CATEGORIES,
    CREDENTIAL_REVIEW_STATUSES,
    CREDENTIAL_TYPES,
    LOCALES,
    ROLES,
    TRANSLATION_ERROR_TYPES,
)


class TokenUser(BaseModel):
    id: int
    username: str
    display_name: str
    email: str | None = None
    role: str
    locale_expertise: str | None = None
    requested_role: str | None = None
    approval_status: str = "approved"
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str = ""
    token_type: str = "bearer"
    user: TokenUser
    session_id: int | None = None
    pending_approval: bool = False
    message: str | None = None


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=64)
    display_name: str | None = Field(default=None, max_length=64)
    email: str | None = None
    requested_role: str = "user"
    locale_expertise: str | None = None

    @field_validator("username")
    @classmethod
    def username_charset(cls, value: str) -> str:
        if not value.replace("_", "").isalnum():
            raise ValueError("用户名仅支持字母、数字和下划线")
        return value

    @field_validator("requested_role")
    @classmethod
    def valid_requested_role(cls, value: str) -> str:
        if value not in ROLES:
            raise ValueError("无效身份")
        return value

    @field_validator("locale_expertise")
    @classmethod
    def valid_locale(cls, value: str | None) -> str | None:
        if value and value not in LOCALES:
            raise ValueError("无效语种")
        return value


class LoginRequest(BaseModel):
    username: str
    password: str


class ProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, max_length=64)
    email: str | None = None


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=64)


class AdminUserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=64)
    display_name: str
    email: str | None = None
    role: str = "user"
    locale_expertise: str | None = None

    @field_validator("role")
    @classmethod
    def valid_role(cls, value: str) -> str:
        if value not in ROLES:
            raise ValueError("无效角色")
        return value


class AdminUserUpdate(BaseModel):
    display_name: str | None = None
    email: str | None = None
    role: str | None = None
    locale_expertise: str | None = None
    is_active: bool | None = None
    approval_status: str | None = None


class AuthorizeUserRequest(BaseModel):
    action: str
    role: str | None = None
    locale_expertise: str | None = None
    comment: str | None = None

    @field_validator("action")
    @classmethod
    def valid_action(cls, value: str) -> str:
        if value not in ("approve", "reject"):
            raise ValueError("无效操作")
        return value

    @field_validator("role")
    @classmethod
    def valid_role(cls, value: str | None) -> str | None:
        if value is not None and value not in ROLES:
            raise ValueError("无效角色")
        return value

    @field_validator("locale_expertise")
    @classmethod
    def valid_locale(cls, value: str | None) -> str | None:
        if value and value not in LOCALES:
            raise ValueError("无效语种")
        return value


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=64)


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    email: str | None
    role: str
    locale_expertise: str | None
    requested_role: str | None = None
    approval_status: str = "approved"
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None

    model_config = {"from_attributes": True}


class CredentialOut(BaseModel):
    id: int
    user_id: int
    username: str
    display_name: str
    credential_type: str
    original_filename: str
    mime_type: str
    file_size: int
    note: str = ""
    review_status: str
    review_comment: str = ""
    created_at: datetime
    reviewed_at: datetime | None = None


class CredentialUpdate(BaseModel):
    credential_type: str | None = None
    note: str | None = None
    review_status: str | None = None
    review_comment: str | None = None

    @field_validator("credential_type")
    @classmethod
    def valid_type(cls, value: str | None) -> str | None:
        if value is not None and value not in CREDENTIAL_TYPES:
            raise ValueError("无效资质类型")
        return value

    @field_validator("review_status")
    @classmethod
    def valid_status(cls, value: str | None) -> str | None:
        if value is not None and value not in CREDENTIAL_REVIEW_STATUSES:
            raise ValueError("无效资质审核状态")
        return value


class TranslationOut(BaseModel):
    locale: str
    title: str
    body: str
    ai_title: str = ""
    ai_body: str = ""
    status: str
    reviewer_id: int | None
    reviewer_name: str | None = None
    error_message: str | None = None
    review_comment: str | None = None
    for_reference_only: bool = False
    model: str | None = None
    mode: str | None = None
    duration_ms: int | None = None


class ManualTranslationError(BaseModel):
    error_type: str = "other"
    original_span: str = ""
    corrected_span: str = ""
    note: str = ""
    start_offset: int = 0
    end_offset: int = 0

    @field_validator("error_type")
    @classmethod
    def valid_error_type(cls, value: str) -> str:
        if value not in TRANSLATION_ERROR_TYPES:
            return "other"
        return value


class ReviewAction(BaseModel):
    comment: str = ""
    title: str | None = None
    body: str | None = None
    manual_errors: list[ManualTranslationError] = []


class ArticleOut(BaseModel):
    id: int
    theme_id: int | None
    theme_title: str | None = None
    author_id: int
    author_name: str | None = None
    category: str
    title: str
    body: str
    source_locale: str
    status: str
    view_count: int
    locale: str = "zh"
    for_reference_only: bool = False
    translation_status: str | None = None
    medical_comment: str = ""
    medical_reviewed_at: datetime | None = None
    withdraw_reason: str = ""
    withdrawn_at: datetime | None = None
    withdrawn_by_name: str | None = None
    translations: list[TranslationOut] = []
    created_at: datetime
    published_at: datetime | None = None


class ArticleListItem(BaseModel):
    id: int
    title: str
    category: str
    status: str
    theme_id: int | None = None
    theme_title: str | None = None
    author_id: int | None = None
    author_name: str | None = None
    locale: str = "zh"
    excerpt: str = ""
    for_reference_only: bool = False
    translation_status: str | None = None
    view_count: int = 0
    published_at: datetime | None = None
    withdraw_reason: str = ""
    withdrawn_at: datetime | None = None
    withdrawn_by_name: str | None = None


class ArticleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = ""
    category: str = "medication_guide"
    theme_id: int | None = None

    @field_validator("category")
    @classmethod
    def valid_category(cls, value: str) -> str:
        if value not in ARTICLE_CATEGORIES:
            raise ValueError("无效分类")
        return value


class ArticleUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    body: str | None = None
    category: str | None = None


class ReviewerAssign(BaseModel):
    reviewer_id: int


class MedicalReviewRequest(BaseModel):
    action: str
    comment: str = ""

    @field_validator("action")
    @classmethod
    def valid_action(cls, value: str) -> str:
        if value not in ("approve", "reject"):
            raise ValueError("无效操作")
        return value


class WithdrawRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class SearchHistoryItem(BaseModel):
    query: str
    created_at: datetime


class HotSearchItem(BaseModel):
    query: str
    count: int


class ThemeOut(BaseModel):
    id: int
    title: str
    description: str
    priority: str
    source: str
    search_count: int
    affected_users_note: str
    assigned_to_id: int | None
    assigned_to_name: str | None = None
    deadline: date | None
    status: str
    origin_query: str | None
    article_id: int | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ThemeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    priority: str = "medium"
    source: str = "manual"
    search_count: int = 0
    affected_users_note: str = ""
    assigned_to_id: int | None = None
    deadline: date | None = None
    origin_query: str | None = None


class ThemeFromUnmet(BaseModel):
    query: str
    priority: str = "medium"
    affected_users_note: str = ""


class SearchResultItem(BaseModel):
    article_id: int
    title: str
    description: str
    category: str
    source: str = "四川民族地区药学科普平台"
    for_reference_only: bool = False
    translation_status: str | None = None
    published_at: datetime | None = None
    view_count: int = 0


class SearchResponse(BaseModel):
    query: str
    has_results: bool
    total: int
    results: list[SearchResultItem]
    related_themes: list[ThemeOut] = []
    unmet_count: int = 0


class UnmetItem(BaseModel):
    query: str
    count: int
    last_searched_at: datetime
    theme_id: int | None = None


class DashboardSummary(BaseModel):
    today_searches: int
    unmet_count: int
    unmet_rate: float
    coverage_rate: float
    word_cloud: list[dict]
    demand_trends: list[dict]
    pending_topics: list[ThemeOut]
    content_stats: list[dict]
    view_trend: list[dict] = []
    top_articles: list[dict] = []
    generation: dict = {}
    conversion: dict = {}


class SessionViewOut(BaseModel):
    article_id: int
    title: str
    locale: str
    created_at: datetime


class SessionOut(BaseModel):
    id: int
    user_id: int
    username: str
    display_name: str
    login_at: datetime
    logout_at: datetime | None = None
    last_seen_at: datetime
    duration_seconds: int
    article_view_count: int
    ended_reason: str | None = None
    is_open: bool = False
    views: list[SessionViewOut] = []


class ArticleViewOut(BaseModel):
    counted: bool
    view_count: int


class TranslationErrorOut(BaseModel):
    id: int
    article_id: int
    article_title: str
    locale: str
    source: str
    error_type: str
    original_span: str
    corrected_span: str = ""
    note: str = ""
    reviewer_name: str | None = None
    created_at: datetime


class ReviewerDefaultOut(BaseModel):
    locale: str
    reviewer_id: int
    reviewer_name: str | None = None


class ReviewerDefaultUpdate(BaseModel):
    reviewer_id: int
