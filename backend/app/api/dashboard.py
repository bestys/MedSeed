from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.themes import serialize_theme
from app.database import get_db
from app.deps import require_roles
from app.models import (
    ARTICLE_CATEGORIES,
    Article,
    ArticleTranslation,
    ArticleView,
    SearchLog,
    Theme,
    TranslationError,
    User,
)
from app.schemas import DashboardSummary
from app.services.translation_quality import covered_chars

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

CATEGORY_LABELS = {
    "medication_guide": ("用药指南", "#4285f4"),
    "disease_edu": ("疾病科普", "#34a853"),
    "side_effect": ("副作用解析", "#fbbc05"),
    "special_population": ("特殊人群用药", "#ea4335"),
}
COLORS = ["#4285f4", "#34a853", "#fbbc05", "#ea4335", "#7c3aed", "#0ea5e9"]


@router.get("/summary", response_model=DashboardSummary)
def summary(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "reviewer")),
):
    start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    today_searches = (
        db.query(func.count(SearchLog.id)).filter(SearchLog.created_at >= start).scalar() or 0
    )
    today_unmet = (
        db.query(func.count(SearchLog.id))
        .filter(SearchLog.created_at >= start, SearchLog.has_results.is_(False))
        .scalar()
        or 0
    )
    total = db.query(func.count(SearchLog.id)).scalar() or 0
    unmet_all = (
        db.query(func.count(SearchLog.id)).filter(SearchLog.has_results.is_(False)).scalar() or 0
    )
    unmet_rate = round((today_unmet / today_searches) * 100, 1) if today_searches else 0.0
    coverage = round(((total - unmet_all) / total) * 100, 1) if total else 0.0

    cloud_rows = (
        db.query(SearchLog.query, func.count(SearchLog.id))
        .group_by(SearchLog.query)
        .order_by(func.count(SearchLog.id).desc())
        .limit(12)
        .all()
    )
    word_cloud = []
    for index, (query, count) in enumerate(cloud_rows):
        word_cloud.append(
            {
                "text": query,
                "count": count,
                "size": min(28, 14 + count // 8),
                "color": COLORS[index % len(COLORS)],
            }
        )

    demand_rows = (
        db.query(SearchLog.query, func.count(SearchLog.id))
        .filter(SearchLog.has_results.is_(False))
        .group_by(SearchLog.query)
        .order_by(func.count(SearchLog.id).desc())
        .limit(5)
        .all()
    )
    demand_trends = [
        {"text": query, "count": f"{count}次", "trend": "up"} for query, count in demand_rows
    ]

    pending = (
        db.query(Theme)
        .options(joinedload(Theme.assignee), joinedload(Theme.articles))
        .filter(Theme.status != "published")
        .order_by(Theme.search_count.desc())
        .limit(6)
        .all()
    )
    content_stats = []
    published_total = (
        db.query(func.count(Article.id)).filter(Article.status == "published").scalar() or 0
    )
    for key in ARTICLE_CATEGORIES:
        count = (
            db.query(func.count(Article.id))
            .filter(Article.status == "published", Article.category == key)
            .scalar()
            or 0
        )
        label, color = CATEGORY_LABELS[key]
        percent = round((count / published_total) * 100) if published_total else 0
        content_stats.append(
            {"key": key, "title": label, "value": str(count), "percentage": percent, "color": color}
        )

    return DashboardSummary(
        today_searches=today_searches,
        unmet_count=today_unmet,
        unmet_rate=unmet_rate,
        coverage_rate=coverage,
        word_cloud=word_cloud,
        demand_trends=demand_trends,
        pending_topics=[serialize_theme(theme) for theme in pending],
        content_stats=content_stats,
        view_trend=_view_trend(db),
        top_articles=_top_articles(db),
        generation=_generation_stats(db),
        conversion=_conversion_stats(db),
    )


def _view_trend(db: Session) -> list[dict]:
    start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=6)
    rows = (
        db.query(func.date(ArticleView.created_at), func.count(ArticleView.id))
        .filter(ArticleView.created_at >= start)
        .group_by(func.date(ArticleView.created_at))
        .all()
    )
    by_day = {}
    for day, count in rows:
        key = day.isoformat()[:10] if hasattr(day, "isoformat") else str(day)[:10]
        by_day[key] = count
    points = []
    for offset in range(7):
        day = (start + timedelta(days=offset)).date()
        key = str(day)
        points.append({"date": key, "count": by_day.get(key, 0)})
    return points


def _top_articles(db: Session) -> list[dict]:
    rows = (
        db.query(Article)
        .filter(Article.status == "published")
        .order_by(Article.view_count.desc(), Article.id.desc())
        .limit(10)
        .all()
    )
    return [{"id": row.id, "title": row.title, "view_count": row.view_count or 0} for row in rows]


def _pick_rows(rows: list[ArticleTranslation]) -> tuple[list[ArticleTranslation], bool]:
    real = [row for row in rows if (row.mode or "") != "stub"]
    return real, bool(rows) and not real


def _generation_stats(db: Session) -> dict:
    rows = (
        db.query(ArticleTranslation)
        .filter(ArticleTranslation.started_at.isnot(None) | ArticleTranslation.duration_ms.isnot(None))
        .all()
    )
    used, using_stub = _pick_rows(rows)
    finished = [row for row in used if row.status not in ("translating",)]
    success = [row for row in finished if row.status != "failed"]
    duration = sum((row.duration_ms or 0) for row in finished)
    output_chars = sum((row.output_chars or 0) for row in success)
    seconds = duration / 1000 if duration else 0
    by_key: dict[tuple[str, str], dict] = defaultdict(lambda: {"count": 0, "duration_ms": 0, "output_chars": 0, "success": 0})
    for row in finished:
        key = (row.model or "unknown", row.locale)
        item = by_key[key]
        item["count"] += 1
        item["duration_ms"] += row.duration_ms or 0
        item["output_chars"] += row.output_chars or 0
        if row.status != "failed":
            item["success"] += 1
    breakdown = []
    for (model, locale), item in sorted(by_key.items()):
        sec = item["duration_ms"] / 1000 if item["duration_ms"] else 0
        breakdown.append(
            {
                "model": model,
                "locale": locale,
                "count": item["count"],
                "success_rate": round((item["success"] / item["count"]) * 100, 1) if item["count"] else 0,
                "avg_duration_ms": int(item["duration_ms"] / item["count"]) if item["count"] else 0,
                "chars_per_sec": round(item["output_chars"] / sec, 1) if sec else 0,
            }
        )
    return {
        "using_stub": using_stub,
        "sample_size": len(finished),
        "success_rate": round((len(success) / len(finished)) * 100, 1) if finished else 0,
        "avg_duration_ms": int(duration / len(finished)) if finished else 0,
        "chars_per_sec": round(output_chars / seconds, 1) if seconds else 0,
        "factors": [
            "所选模型（不同采购模型速度不同）",
            "语种：英文通常快于藏语、彝语、羌语",
            "原文长度：字数越多耗时越长",
            "是否重试：质量校验失败会再请求一次",
            "TRANSLATION_MODE=stub 为占位译文，不代表真实模型效率",
        ],
        "by_model_locale": breakdown,
    }


def _conversion_stats(db: Session) -> dict:
    reviewed = (
        db.query(ArticleTranslation)
        .filter(ArticleTranslation.status.in_(["approved", "rejected"]))
        .all()
    )
    used, using_stub = _pick_rows(reviewed)
    approved = [row for row in used if row.status == "approved"]
    errors = (
        db.query(TranslationError)
        .filter(TranslationError.translation_id.in_([row.id for row in approved] or [0]))
        .all()
    )
    by_translation: dict[int, list[TranslationError]] = defaultdict(list)
    type_counts: dict[str, int] = defaultdict(int)
    for item in errors:
        by_translation[item.translation_id].append(item)
        type_counts[item.error_type] += 1
    first_pass = 0
    rates = []
    by_key: dict[tuple[str, str], dict] = defaultdict(lambda: {"count": 0, "first_pass": 0, "rate_sum": 0.0})
    for row in approved:
        ai_text = (row.ai_title or "") + (row.ai_body or "")
        ranges = [(item.start_offset, item.end_offset) for item in by_translation.get(row.id, [])]
        rate = covered_chars(len(ai_text), ranges) / max(len(ai_text), 1)
        rates.append(rate)
        if not ranges:
            first_pass += 1
        key = (row.model or "unknown", row.locale)
        by_key[key]["count"] += 1
        by_key[key]["rate_sum"] += rate
        if not ranges:
            by_key[key]["first_pass"] += 1
    avg_rate = sum(rates) / len(rates) if rates else 0
    breakdown = []
    for (model, locale), item in sorted(by_key.items()):
        rev = item["rate_sum"] / item["count"] if item["count"] else 0
        breakdown.append(
            {
                "model": model,
                "locale": locale,
                "count": item["count"],
                "conversion_rate": round((1 - rev) * 100, 1),
                "first_pass_rate": round((item["first_pass"] / item["count"]) * 100, 1) if item["count"] else 0,
            }
        )
    return {
        "using_stub": using_stub,
        "sample_size": len(approved),
        "conversion_rate": round((1 - avg_rate) * 100, 1),
        "first_pass_rate": round((first_pass / len(approved)) * 100, 1) if approved else 0,
        "error_types": [{"type": key, "count": value} for key, value in sorted(type_counts.items())],
        "note": "转换效率 = 1 - 修订率。修订率来自自动 diff 与人工圈选覆盖字数，按模型×语种对照生成效率。",
        "by_model_locale": breakdown,
    }
