import asyncio
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.seed import SEED_PASSWORD


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, username: str, password: str = SEED_PASSWORD):
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_register_and_duplicate(client: TestClient):
    username = f"u_{uuid.uuid4().hex[:8]}"
    payload = {"username": username, "password": "Password123", "display_name": "测试用户"}
    created = client.post("/api/auth/register", json=payload)
    assert created.status_code == 200
    assert created.json()["user"]["role"] == "user"
    assert created.json()["user"]["approval_status"] == "approved"
    assert created.json()["access_token"]
    assert created.json()["pending_approval"] is False
    duplicate = client.post("/api/auth/register", json=payload)
    assert duplicate.status_code == 400


def _reviewer_register(client: TestClient, username: str, locale: str = "en"):
    return client.post(
        "/api/auth/register",
        data={
            "username": username,
            "password": "Password123",
            "display_name": "待审审批人",
            "requested_role": "reviewer",
            "locale_expertise": locale,
            "credential_type": "pharmacist_license",
            "credential_note": "测试药师证",
        },
        files=[("files", ("license.pdf", b"%PDF-1.4 test-license", "application/pdf"))],
    )


def test_reviewer_register_requires_credential(client: TestClient):
    username = f"r_{uuid.uuid4().hex[:8]}"
    created = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "password": "Password123",
            "requested_role": "reviewer",
        },
    )
    assert created.status_code == 400
    assert "资质" in created.json()["detail"]


def test_privileged_register_needs_admin_authorize(client: TestClient):
    username = f"r_{uuid.uuid4().hex[:8]}"
    created = _reviewer_register(client, username)
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["pending_approval"] is True
    assert body["access_token"] == ""
    assert body["user"]["role"] == "user"
    assert body["user"]["approval_status"] == "pending"
    user_id = body["user"]["id"]

    blocked = client.post("/api/auth/login", json={"username": username, "password": "Password123"})
    assert blocked.status_code == 403

    admin = login(client, "admin")
    pending = client.get("/api/admin/users", params={"approval_status": "pending"}, headers=admin)
    assert pending.status_code == 200
    assert any(row["username"] == username for row in pending.json())
    credentials = client.get("/api/admin/credentials", params={"user_id": user_id}, headers=admin)
    assert credentials.status_code == 200
    assert len(credentials.json()) == 1
    cred = credentials.json()[0]
    assert cred["credential_type"] == "pharmacist_license"
    downloaded = client.get(f"/api/admin/credentials/{cred['id']}/file", headers=admin)
    assert downloaded.status_code == 200
    assert downloaded.content.startswith(b"%PDF")
    verified = client.patch(
        f"/api/admin/credentials/{cred['id']}",
        headers=admin,
        json={"review_status": "verified", "review_comment": "证照有效"},
    )
    assert verified.status_code == 200
    assert verified.json()["review_status"] == "verified"

    approved = client.post(
        f"/api/admin/users/{user_id}/authorize",
        headers=admin,
        json={"action": "approve", "role": "reviewer", "locale_expertise": "en"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["role"] == "reviewer"
    assert approved.json()["approval_status"] == "approved"
    assert approved.json()["locale_expertise"] == "en"

    headers = login(client, username)
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role"] == "reviewer"


def test_privileged_register_can_be_rejected(client: TestClient):
    username = f"a_{uuid.uuid4().hex[:8]}"
    created = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "password": "Password123",
            "requested_role": "admin",
        },
    )
    assert created.status_code == 200
    user_id = created.json()["user"]["id"]
    admin = login(client, "admin")
    rejected = client.post(
        f"/api/admin/users/{user_id}/authorize",
        headers=admin,
        json={"action": "reject"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["approval_status"] == "rejected"
    blocked = client.post("/api/auth/login", json={"username": username, "password": "Password123"})
    assert blocked.status_code == 403
    assert "未通过" in blocked.json()["detail"]


def test_weak_password_rejected(client: TestClient):
    response = client.post(
        "/api/auth/register",
        json={"username": "ab", "password": "123"},
    )
    assert response.status_code == 422


def test_non_admin_cannot_list_users(client: TestClient):
    headers = login(client, "demo")
    response = client.get("/api/admin/users", headers=headers)
    assert response.status_code == 403


def test_search_aspirin_has_results(client: TestClient):
    response = client.get("/api/search", params={"q": "阿司匹林"})
    assert response.status_code == 200
    data = response.json()
    assert data["has_results"] is True
    assert data["total"] >= 1
    assert any("阿司匹林" in item["title"] for item in data["results"])


def test_trade_alias_finds_generic_article(client: TestClient):
    aspirin = client.get("/api/search", params={"q": "拜阿司匹灵"})
    assert aspirin.status_code == 200, aspirin.text
    assert any("阿司匹林" in item["title"] for item in aspirin.json()["results"])
    fever = client.get("/api/search", params={"q": "扑热息痛"})
    assert any("儿童" in item["title"] for item in fever.json()["results"])

    generic = f"试验药{uuid.uuid4().hex[:6]}"
    trade = f"商品名{uuid.uuid4().hex[:6]}"
    from app.database import SessionLocal
    from app.models import DrugAlias, SearchLog

    db = SessionLocal()
    try:
        db.add(DrugAlias(generic_name=generic, alias=trade, kind="trade"))
        db.commit()
    finally:
        db.close()

    headers = login(client, "zhangyaoshi")
    article_id = _create_draft(client, headers, f"标题{generic}", f"正文只写通用名{generic}。")
    client.post(f"/api/articles/{article_id}/publish", headers=headers)
    hidden = client.get("/api/search", params={"q": trade}).json()
    assert all(item["article_id"] != article_id for item in hidden["results"])
    _approve_medical(client, article_id)
    visible = client.get("/api/search", params={"q": trade}).json()
    assert any(item["article_id"] == article_id for item in visible["results"])
    admin = login(client, "admin")
    withdrawn = client.post(
        f"/api/articles/{article_id}/withdraw",
        headers=admin,
        json={"reason": "别名测试下架"},
    )
    assert withdrawn.status_code == 200, withdrawn.text
    after = client.get("/api/search", params={"q": trade}).json()
    assert all(item["article_id"] != article_id for item in after["results"])
    client.delete(f"/api/articles/{article_id}", headers=headers)

    db = SessionLocal()
    try:
        db.query(DrugAlias).filter(DrugAlias.alias == trade).delete()
        db.query(SearchLog).filter(SearchLog.query == trade).delete()
        db.commit()
    finally:
        db.close()


def test_search_uses_index_order_and_falls_back(client: TestClient, monkeypatch):
    import app.api.search as search_api
    from app.models import Article

    original_match = search_api.match_articles
    articles = client.get("/api/articles").json()
    aspirin = [item for item in articles if "阿司匹林" in item["title"]]
    assert len(aspirin) >= 2
    ranked = [aspirin[1]["id"], aspirin[0]["id"]]
    child = next(item for item in articles if "儿童" in item["title"])
    calls: list[tuple[str, str]] = []

    def fake_search(query, locale="zh", limit=50):
        calls.append((query, locale))
        if query == "阿司匹林":
            return ranked
        return []

    def extra_scan(db, q, locale, viewer=None):
        rows = original_match(db, q, locale, viewer)
        extra = db.get(Article, child["id"])
        if extra is not None and all(row.id != extra.id for row in rows):
            rows.append(extra)
        return rows

    monkeypatch.setattr("app.services.search_index.index_available", lambda: True)
    monkeypatch.setattr("app.services.search_index.prepare_index", lambda: None)
    monkeypatch.setattr("app.services.search_index.reindex_if_needed", lambda db: None)
    monkeypatch.setattr("app.services.search_index.search_ids", fake_search)
    monkeypatch.setattr("app.api.search.match_articles", extra_scan)
    ordered = client.get("/api/search", params={"q": "阿司匹林", "locale": "en"}).json()
    assert [item["article_id"] for item in ordered["results"]] == ranked
    assert ("阿司匹林", "en") in calls

    def explode(query, locale="zh", limit=50):
        raise RuntimeError("meili down")

    monkeypatch.setattr("app.services.search_index.search_ids", explode)
    fallback = client.get("/api/search", params={"q": "阿司匹林"})
    assert fallback.status_code == 200
    assert fallback.json()["has_results"] is True
    assert any(item["article_id"] == child["id"] for item in fallback.json()["results"])


def test_index_document_marks_reference_and_hides_rejected():
    from types import SimpleNamespace

    from app.services.search_index import _document

    article = SimpleNamespace(
        id=1,
        title="阿司匹林说明",
        body="正文提到阿司匹林。",
        category="side_effect",
        translations=[
            SimpleNamespace(locale="en", status="pending_review", title="Aspirin", body="English body"),
            SimpleNamespace(locale="bo", status="approved", title="藏语标题", body="藏语正文"),
            SimpleNamespace(locale="ii", status="rejected", title="应隐藏", body="驳回正文"),
            SimpleNamespace(locale="qxs", status="failed", title="失败标题", body="失败正文"),
        ],
    )
    doc = _document(article, {"阿司匹林": ["拜阿司匹灵", "乙酰水杨酸"]})
    assert "拜阿司匹灵" in doc["aliases"]
    assert doc["title_en"] == "Aspirin"
    assert doc["body_en"] == "English body"
    assert doc["for_reference_en"] is True
    assert doc["for_reference_bo"] is False
    assert doc["body_bo"] == "藏语正文"
    assert doc["title_ii"] == ""
    assert doc["body_ii"] == ""
    assert doc["body_qxs"] == ""
    assert doc["for_reference_ii"] is False


def test_search_unmet_logs_false(client: TestClient):
    query = f"不存在的药{uuid.uuid4().hex[:6]}"
    response = client.get("/api/search", params={"q": query})
    data = response.json()
    assert data["has_results"] is False
    assert data["unmet_count"] == 1
    again = client.get("/api/search", params={"q": query}).json()
    assert again["has_results"] is False
    assert again["unmet_count"] == 2
    headers = login(client, "admin")
    unmet = client.get("/api/search/unmet", headers=headers)
    assert unmet.status_code == 200
    item = next(row for row in unmet.json() if row["query"] == query)
    assert item["theme_id"] is None
    themes = client.get("/api/themes", headers=headers)
    assert not any(row.get("origin_query") == query or row["title"] == query for row in themes.json())
    from app.database import SessionLocal
    from app.models import SearchLog

    db = SessionLocal()
    try:
        db.query(SearchLog).filter(SearchLog.query == query).delete()
        db.commit()
    finally:
        db.close()


def test_unmet_query_leaves_search_list_after_theme_created(client: TestClient):
    query = f"待生成主题{uuid.uuid4().hex[:6]}"
    client.get("/api/search", params={"q": query})
    headers = login(client, "admin")
    created = client.post(
        "/api/themes/from-unmet",
        headers=headers,
        json={"query": query, "priority": "high"},
    )
    assert created.status_code == 200
    theme_id = created.json()["id"]
    unmet = next(row for row in client.get("/api/search/unmet", headers=headers).json() if row["query"] == query)
    assert unmet["theme_id"] == theme_id
    themes = client.get("/api/themes", headers=headers).json()
    assert any(row["id"] == theme_id for row in themes)
    xyz = next(row for row in client.get("/api/search/unmet", headers=headers).json() if row["query"] == "新型降糖药XYZ副作用")
    assert xyz["theme_id"] is not None
    from app.database import SessionLocal
    from app.models import Article, SearchLog, Theme

    db = SessionLocal()
    try:
        db.query(Article).filter(Article.theme_id == theme_id).update({"theme_id": None})
        theme = db.get(Theme, theme_id)
        if theme is not None:
            db.delete(theme)
        db.query(SearchLog).filter(SearchLog.query == query).delete()
        db.commit()
    finally:
        db.close()


def test_unapproved_translation_is_for_reference(client: TestClient):
    search = client.get("/api/search", params={"q": "阿司匹林", "locale": "bo"})
    hit = next(item for item in search.json()["results"] if item["for_reference_only"])
    assert hit["translation_status"] == "pending_review"
    detail = client.get(f"/api/articles/{hit['article_id']}", params={"locale": "bo"})
    assert detail.json()["for_reference_only"] is True


def test_approved_english_not_for_reference(client: TestClient):
    search = client.get("/api/search", params={"q": "阿司匹林", "locale": "en"})
    english = [item for item in search.json()["results"] if "Aspirin" in item["title"] or "aspirin" in item["title"].lower()]
    assert english
    assert all(item["for_reference_only"] is False for item in english)


def test_start_creation_binds_theme(client: TestClient):
    headers = login(client, "zhangyaoshi")
    themes = client.get("/api/themes", headers=headers).json()
    xyz = next(item for item in themes if "XYZ" in item["title"])
    created = client.post(f"/api/themes/{xyz['id']}/start-creation", headers=headers)
    assert created.status_code == 200
    article_id = created.json()["article_id"]
    article = client.get(f"/api/articles/{article_id}", headers=headers).json()
    assert article["theme_id"] == xyz["id"]
    assert article["status"] == "draft"


def _create_draft(client: TestClient, headers: dict, title: str, body: str = "这是用于测试的药学科普正文。") -> int:
    created = client.post(
        "/api/articles",
        headers=headers,
        json={"title": title, "body": body, "category": "disease_edu"},
    )
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _approve_medical(client: TestClient, article_id: int) -> dict:
    admin = login(client, "admin")
    approved = client.post(
        f"/api/articles/{article_id}/medical-review",
        headers=admin,
        json={"action": "approve", "comment": "内容可用"},
    )
    assert approved.status_code == 200, approved.text
    return approved.json()


def test_publish_waits_for_medical_review(client: TestClient):
    reader = login(client, "demo")
    denied = client.post(
        "/api/articles",
        headers=reader,
        json={"title": "读者不能写", "body": "正文", "category": "disease_edu"},
    )
    assert denied.status_code == 403
    language = login(client, "reviewer_en")
    denied_language = client.post(
        "/api/articles",
        headers=language,
        json={"title": "语种审批人不能写", "body": "正文", "category": "disease_edu"},
    )
    assert denied_language.status_code == 403

    headers = login(client, "zhangyaoshi")
    title = f"测试发布{uuid.uuid4().hex[:6]}"
    article_id = _create_draft(client, headers, title)
    reader_publish = client.post(f"/api/articles/{article_id}/publish", headers=reader)
    assert reader_publish.status_code == 403
    reader_edit = client.put(
        f"/api/articles/{article_id}",
        headers=reader,
        json={"title": "读者改标题"},
    )
    assert reader_edit.status_code == 403
    themes = client.get("/api/themes", headers=headers).json()
    theme_id = themes[0]["id"]
    assert client.post(f"/api/themes/{theme_id}/claim", headers=reader).status_code == 403
    assert client.post(f"/api/themes/{theme_id}/start-creation", headers=reader).status_code == 403

    published = client.post(f"/api/articles/{article_id}/publish", headers=headers)
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "pending_medical"
    assert published.json()["translations"] == []
    assert all(item["id"] != article_id for item in client.get("/api/articles").json())
    assert client.get(f"/api/articles/{article_id}").status_code == 404
    hidden_search = client.get("/api/search", params={"q": title}).json()
    assert hidden_search["has_results"] is False
    self_review = client.post(
        f"/api/articles/{article_id}/medical-review",
        headers=headers,
        json={"action": "approve", "comment": "自己审"},
    )
    assert self_review.status_code == 403

    approved = _approve_medical(client, article_id)
    assert approved["status"] == "published"
    locales = {item["locale"] for item in approved["translations"]}
    assert locales == {"en", "bo", "ii", "qxs"}
    assert all(item["status"] == "pending_review" for item in approved["translations"])
    defaults = {
        row["locale"]: row["reviewer_id"]
        for row in client.get("/api/settings/reviewer-defaults", headers=login(client, "admin")).json()
    }
    assert all(item["reviewer_id"] == defaults[item["locale"]] for item in approved["translations"])
    assert all(item["title"] and item["body"] for item in approved["translations"])
    visible = client.get("/api/search", params={"q": title}).json()
    assert visible["has_results"] is True
    client.delete(f"/api/articles/{article_id}", headers=headers)


def test_medical_reject_withdraw_and_hidden_translation(client: TestClient):
    headers = login(client, "zhangyaoshi")
    rejected_title = f"驳回稿{uuid.uuid4().hex[:6]}"
    rejected_id = _create_draft(client, headers, rejected_title)
    client.post(f"/api/articles/{rejected_id}/publish", headers=headers)
    admin = login(client, "admin")
    empty_reject = client.post(
        f"/api/articles/{rejected_id}/medical-review",
        headers=admin,
        json={"action": "reject", "comment": "  "},
    )
    assert empty_reject.status_code == 400
    rejected = client.post(
        f"/api/articles/{rejected_id}/medical-review",
        headers=admin,
        json={"action": "reject", "comment": "剂量写得不清楚"},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "draft"
    assert rejected.json()["medical_comment"] == "剂量写得不清楚"
    client.delete(f"/api/articles/{rejected_id}", headers=headers)

    title = f"下架稿{uuid.uuid4().hex[:6]}"
    article_id = _create_draft(client, headers, title, "用于测试下架和驳回译文。")
    client.post(f"/api/articles/{article_id}/publish", headers=headers)
    _approve_medical(client, article_id)
    hidden = client.post(
        f"/api/articles/{article_id}/translations/en/reject",
        headers=admin,
        json={"comment": "术语不对"},
    )
    assert hidden.status_code == 200, hidden.text
    public = client.get(f"/api/articles/{article_id}", params={"locale": "en"}).json()
    assert public["translation_status"] == "rejected"
    assert public["title"] == ""
    assert public["body"] == ""
    english = next(item for item in public["translations"] if item["locale"] == "en")
    assert english["title"] == ""
    assert english["body"] == ""
    author_view = client.get(f"/api/articles/{article_id}", params={"locale": "en"}, headers=headers).json()
    assert author_view["body"]

    pharmacist_withdraw = client.post(
        f"/api/articles/{article_id}/withdraw",
        headers=headers,
        json={"reason": "药师不能下架"},
    )
    assert pharmacist_withdraw.status_code == 403
    blank_reason = client.post(
        f"/api/articles/{article_id}/withdraw",
        headers=admin,
        json={"reason": "   "},
    )
    assert blank_reason.status_code == 400

    withdrawn = client.post(
        f"/api/articles/{article_id}/withdraw",
        headers=admin,
        json={"reason": "内容需要修订"},
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "withdrawn"
    assert withdrawn.json()["withdraw_reason"] == "内容需要修订"
    assert withdrawn.json()["withdrawn_at"]
    admin_name = client.get("/api/auth/me", headers=admin).json()["display_name"]
    assert withdrawn.json()["withdrawn_by_name"] == admin_name
    assert client.get(f"/api/articles/{article_id}").status_code == 404
    assert client.get("/api/search", params={"q": title}).json()["has_results"] is False
    kept = client.get(f"/api/articles/{article_id}", headers=admin).json()
    assert kept["status"] == "withdrawn"
    assert kept["withdrawn_by_name"] == admin_name
    assert kept["withdraw_reason"] == "内容需要修订"
    listed = client.get("/api/articles", params={"include_all": True}, headers=admin).json()
    row = next(item for item in listed if item["id"] == article_id)
    assert row["status"] == "withdrawn"
    assert row["withdrawn_by_name"] == admin_name
    assert row["withdraw_reason"] == "内容需要修订"
    assert row["withdrawn_at"]
    client.delete(f"/api/articles/{article_id}", headers=headers)
    from app.database import SessionLocal
    from app.models import SearchLog

    db = SessionLocal()
    try:
        db.query(SearchLog).filter(SearchLog.query == title).delete()
        db.commit()
    finally:
        db.close()


def test_homepage_disclaimer_and_author_gate():
    root = Path(__file__).resolve().parents[2]
    home = (root / "frontend/src/views/home/HomePage.vue").read_text(encoding="utf-8")
    for banned in ("药物相互作用", "科普视频", "附近药店", "高血压药副作用", "胃药饭前吃还是饭后吃"):
        assert banned not in home
    assert "/api/search/hot" in home
    assert "/api/search/history" in home
    assert "medication_guide" in home
    detail = (root / "frontend/src/views/article/ArticleDetailPage.vue").read_text(encoding="utf-8")
    assert "本内容用于药学科普，不能替代执业药师或医师的个性化指导。" in detail
    assert "该语种译文未通过审批" in detail
    assert "withdrawn_by_name" in detail
    profile = (root / "frontend/src/views/user/ProfilePage.vue").read_text(encoding="utf-8")
    assert 'v-if="auth.canAuthor"' in profile
    router = (root / "frontend/src/router/index.js").read_text(encoding="utf-8")
    assert "authorsOnly" in router
    content = (root / "frontend/src/views/admin/ContentPage.vue").read_text(encoding="utf-8")
    assert "withdrawn_by_name" in content
    assert "下架记录" in content
    results = (root / "frontend/src/views/search/SearchResults.vue").read_text(encoding="utf-8")
    assert "暂未找到相关内容" in results
    assert "未满足需求" in results
    for banned in ("预计1周内上线", "联系药师人工解答", "订阅主题更新通知"):
        assert banned not in results


def test_logged_in_search_history(client: TestClient):
    headers = login(client, "demo")
    client.delete("/api/search/history", headers=headers)
    query = f"历史词{uuid.uuid4().hex[:6]}"
    client.get("/api/search", params={"q": query}, headers=headers)
    client.get("/api/search", params={"q": query}, headers=headers)
    history = client.get("/api/search/history", headers=headers)
    assert history.status_code == 200, history.text
    queries = [item["query"] for item in history.json()]
    assert queries.count(query) == 1
    cleared = client.delete("/api/search/history", headers=headers)
    assert cleared.status_code == 200
    assert client.get("/api/search/history", headers=headers).json() == []
    assert client.get("/api/search/history").status_code == 401


def test_hot_search_counts_real_queries(client: TestClient):
    from sqlalchemy import func

    from app.database import SessionLocal
    from app.models import SearchLog

    query = f"热门词{uuid.uuid4().hex[:8]}"
    searched = client.get("/api/search", params={"q": query})
    assert searched.status_code == 200, searched.text
    too_small = client.get("/api/search/hot", params={"limit": 0})
    assert too_small.status_code == 422
    hot = client.get("/api/search/hot", params={"limit": 8})
    assert hot.status_code == 200, hot.text
    items = hot.json()
    assert items
    assert items == sorted(items, key=lambda item: (-item["count"], item["query"]))
    db = SessionLocal()
    try:
        rows = (
            db.query(SearchLog.query, func.count(SearchLog.id))
            .group_by(SearchLog.query)
            .order_by(func.count(SearchLog.id).desc(), SearchLog.query.asc())
            .limit(8)
            .all()
        )
        assert [(item["query"], item["count"]) for item in items] == [(text, count) for text, count in rows]
        counted = (
            db.query(func.count(SearchLog.id)).filter(SearchLog.query == query).scalar()
        )
        assert counted == 1
        db.query(SearchLog).filter(SearchLog.query == query).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_non_reviewer_cannot_approve(client: TestClient):
    headers = login(client, "demo")
    articles = client.get("/api/articles").json()
    aspirin = next(item for item in articles if "阿司匹林" in item["title"])
    response = client.post(
        f"/api/articles/{aspirin['id']}/translations/bo/approve",
        headers=headers,
        json={"comment": "nope"},
    )
    assert response.status_code in (401, 403)


def test_delete_theme_unbinds_articles(client: TestClient):
    headers = login(client, "admin")
    title = f"待删主题{uuid.uuid4().hex[:6]}"
    created = client.post(
        "/api/themes",
        headers=headers,
        json={"title": title, "description": "删除测试", "priority": "low"},
    )
    assert created.status_code == 200
    theme_id = created.json()["id"]
    started = client.post(f"/api/themes/{theme_id}/start-creation", headers=headers)
    assert started.status_code == 200
    article_id = started.json()["article_id"]

    forbidden = client.delete(f"/api/themes/{theme_id}", headers=login(client, "demo"))
    assert forbidden.status_code == 403

    deleted = client.delete(f"/api/themes/{theme_id}", headers=headers)
    assert deleted.status_code == 200
    themes = client.get("/api/themes", headers=headers).json()
    assert all(item["id"] != theme_id for item in themes)
    article = client.get(f"/api/articles/{article_id}", headers=headers).json()
    assert article["theme_id"] is None


def test_delete_article_removes_content(client: TestClient):
    headers = login(client, "zhangyaoshi")
    created = client.post(
        "/api/articles",
        headers=headers,
        json={
            "title": f"待删文章{uuid.uuid4().hex[:6]}",
            "body": "用于测试删除的药学科普正文。",
            "category": "disease_edu",
        },
    )
    assert created.status_code == 200
    article_id = created.json()["id"]
    published = client.post(f"/api/articles/{article_id}/publish", headers=headers)
    assert published.status_code == 200, published.text

    forbidden = client.delete(f"/api/articles/{article_id}", headers=login(client, "demo"))
    assert forbidden.status_code == 403

    deleted = client.delete(f"/api/articles/{article_id}", headers=headers)
    assert deleted.status_code == 200, deleted.text
    missing = client.get(f"/api/articles/{article_id}", headers=headers)
    assert missing.status_code == 404


def test_language_reviewer_inbox_only_own_locale(client: TestClient):
    headers = login(client, "reviewer_bo")
    inbox = client.get("/api/approvals/inbox", headers=headers)
    assert inbox.status_code == 200
    items = inbox.json()
    assert items, "藏语审批人应能看到待审"
    for article in items:
        locales = {row["locale"] for row in article["translations"]}
        assert locales == {"bo"}
        assert all(row["status"] == "pending_review" for row in article["translations"])

    other = login(client, "reviewer_ii")
    yi_inbox = client.get("/api/approvals/inbox", headers=other).json()
    for article in yi_inbox:
        assert {row["locale"] for row in article["translations"]} == {"ii"}

    aspirin = next(item for item in client.get("/api/articles").json() if "阿司匹林" in item["title"])
    forbidden = client.post(
        f"/api/articles/{aspirin['id']}/translations/ii/approve",
        headers=headers,
        json={"comment": "wrong locale"},
    )
    assert forbidden.status_code == 403


def test_article_view_counts_once_per_session(client: TestClient):
    headers = login(client, "demo")
    article_id = client.get("/api/articles").json()[0]["id"]
    before = client.get(f"/api/articles/{article_id}").json()["view_count"]
    first = client.post(f"/api/articles/{article_id}/view", headers=headers)
    assert first.status_code == 200, first.text
    assert first.json()["counted"] is True
    assert first.json()["view_count"] == before + 1
    second = client.post(f"/api/articles/{article_id}/view", headers=headers)
    assert second.json()["counted"] is False
    assert second.json()["view_count"] == first.json()["view_count"]
    after_get = client.get(f"/api/articles/{article_id}").json()["view_count"]
    assert after_get == first.json()["view_count"]


def test_session_heartbeat_logout_and_activity(client: TestClient):
    logged_in = client.post(
        "/api/auth/login", json={"username": "demo", "password": SEED_PASSWORD}
    )
    assert logged_in.status_code == 200, logged_in.text
    headers = {"Authorization": f"Bearer {logged_in.json()['access_token']}"}
    session_id = logged_in.json()["session_id"]
    heartbeat = client.post("/api/auth/heartbeat", headers=headers)
    assert heartbeat.status_code == 200
    assert heartbeat.json()["expired"] is False
    article_id = client.get("/api/articles").json()[0]["id"]
    viewed = client.post(f"/api/articles/{article_id}/view", headers=headers)
    assert viewed.json()["counted"] is True
    admin = login(client, "admin")
    detail = client.get(f"/api/admin/sessions/{session_id}", headers=admin)
    assert detail.status_code == 200
    assert detail.json()["article_view_count"] >= 1
    assert any(item["article_id"] == article_id for item in detail.json()["views"])
    closed = client.post("/api/auth/logout", headers=headers)
    assert closed.status_code == 200
    after = client.get(f"/api/admin/sessions/{session_id}", headers=admin).json()
    assert after["ended_reason"] == "logout"


def test_approve_records_errors_and_dashboard_metrics(client: TestClient):
    headers = login(client, "zhangyaoshi")
    created = client.post(
        "/api/articles",
        headers=headers,
        json={
            "title": f"效率测试{uuid.uuid4().hex[:6]}",
            "body": "用于测试翻译效率与审批修订。",
            "category": "disease_edu",
        },
    )
    article_id = created.json()["id"]
    published = client.post(f"/api/articles/{article_id}/publish", headers=headers)
    assert published.status_code == 200, published.text
    approved_medical = _approve_medical(client, article_id)
    english = next(item for item in approved_medical["translations"] if item["locale"] == "en")
    assert english["ai_title"]
    assert english["mode"] == "stub"
    admin = login(client, "admin")
    approved = client.post(
        f"/api/articles/{article_id}/translations/en/approve",
        headers=admin,
        json={
            "comment": "修正术语",
            "title": "Corrected English title",
            "body": "Corrected English body",
            "manual_errors": [
                {
                    "error_type": "term",
                    "original_span": "[EN]",
                    "note": "占位前缀不应保留",
                    "start_offset": 0,
                    "end_offset": 4,
                }
            ],
        },
    )
    assert approved.status_code == 200, approved.text
    errors = client.get("/api/admin/translation-errors", headers=admin)
    assert errors.status_code == 200, errors.text
    marked = [row for row in errors.json() if row["article_id"] == article_id]
    assert marked
    assert any(row["error_type"] == "term" and row["source"] == "manual" for row in marked)
    filtered = client.get(
        "/api/admin/translation-errors",
        params={"article_id": article_id, "locale": "en", "source": "manual", "error_type": "term"},
        headers=admin,
    )
    assert filtered.status_code == 200
    assert all(row["article_id"] == article_id for row in filtered.json())
    reviewer = login(client, "reviewer_en")
    reviewer_list = client.get("/api/admin/translation-errors", headers=reviewer)
    assert reviewer_list.status_code == 200
    assert any(row["article_id"] == article_id for row in reviewer_list.json())
    forbidden = client.get("/api/admin/translation-errors", headers=headers)
    # zhangyaoshi is reviewer without locale; still allowed, but should see own marks or none
    assert forbidden.status_code == 200
    demo = login(client, "demo")
    denied = client.get("/api/admin/translation-errors", headers=demo)
    assert denied.status_code == 403
    dashboard = client.get("/api/dashboard/summary", headers=admin)
    assert dashboard.status_code == 200
    body = dashboard.json()
    assert all(row["model"] != "stub" for row in body["generation"]["by_model_locale"])
    assert all(row["model"] != "stub" for row in body["conversion"]["by_model_locale"])
    assert isinstance(body["view_trend"], list)
    assert isinstance(body["top_articles"], list)
    client.delete(f"/api/articles/{article_id}", headers=headers)


def test_siliconflow_without_key_fails(client: TestClient, monkeypatch):
    from app.database import SessionLocal
    from app.models import SearchLog
    from app.services import translator

    monkeypatch.setattr(translator.settings, "translation_mode", "siliconflow")
    monkeypatch.setattr(translator.settings, "siliconflow_api_key", "")
    with pytest.raises(ValueError, match="未配置翻译服务"):
        asyncio.run(translator.translate_article("标题", "正文", "en"))

    headers = login(client, "zhangyaoshi")
    title = f"无密钥{uuid.uuid4().hex[:6]}"
    article_id = _create_draft(client, headers, title, "没有翻译服务时不应生成假译文。")
    published = client.post(f"/api/articles/{article_id}/publish", headers=headers)
    assert published.status_code == 200, published.text
    approved = _approve_medical(client, article_id)
    assert approved["status"] == "published"
    translations = approved["translations"]
    assert {item["locale"] for item in translations} == {"en", "bo", "ii", "qxs"}
    for item in translations:
        assert item["status"] == "failed"
        assert item["title"] == ""
        assert item["body"] == ""
        assert "未配置翻译服务" in (item["error_message"] or "")
        for prefix in ("[EN]", "[BO]", "[II]", "[QXS]"):
            assert prefix not in item["title"]
            assert prefix not in item["body"]
    found = client.get("/api/search", params={"q": title}).json()
    assert found["has_results"] is True
    client.delete(f"/api/articles/{article_id}", headers=headers)
    db = SessionLocal()
    try:
        db.query(SearchLog).filter(SearchLog.query == title).delete()
        db.commit()
    finally:
        db.close()


def test_dashboard_skips_stub_samples():
    from types import SimpleNamespace

    from app.api.dashboard import _pick_rows

    stub = SimpleNamespace(mode="stub")
    real = SimpleNamespace(mode="siliconflow")
    rows, using_stub = _pick_rows([stub])
    assert rows == []
    assert using_stub is True
    rows, using_stub = _pick_rows([stub, real])
    assert rows == [real]
    assert using_stub is False


def test_last_admin_and_default_reviewer(client: TestClient):
    admin = login(client, "admin")
    me = client.get("/api/auth/me", headers=admin).json()
    blocked = client.patch(
        f"/api/admin/users/{me['id']}",
        headers=admin,
        json={"is_active": False},
    )
    assert blocked.status_code == 400
    assert "管理员" in blocked.json()["detail"]
    demoted = client.patch(
        f"/api/admin/users/{me['id']}",
        headers=admin,
        json={"role": "user"},
    )
    assert demoted.status_code == 400
    assert client.get("/api/auth/me", headers=admin).json()["role"] == "admin"

    defaults = client.get("/api/settings/reviewer-defaults", headers=admin)
    assert defaults.status_code == 200
    english = next(row for row in defaults.json() if row["locale"] == "en")
    users = client.get("/api/admin/users", headers=admin).json()
    reviewer_en = next(row for row in users if row["username"] == "reviewer_en")
    reviewer_bo = next(row for row in users if row["username"] == "reviewer_bo")
    assert english["reviewer_id"] == reviewer_en["id"]
    switched = client.put(
        "/api/settings/reviewer-defaults/en",
        headers=admin,
        json={"reviewer_id": reviewer_bo["id"]},
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["reviewer_id"] == reviewer_bo["id"]
    restored = client.put(
        "/api/settings/reviewer-defaults/en",
        headers=admin,
        json={"reviewer_id": reviewer_en["id"]},
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["reviewer_id"] == reviewer_en["id"]


def test_expired_token_is_rejected(client: TestClient):
    from datetime import datetime, timedelta

    from jose import jwt

    from app.config import settings

    headers = login(client, "demo")
    token = headers["Authorization"].split()[1]
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    payload["exp"] = datetime.utcnow() - timedelta(minutes=1)
    expired = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_credential_file_is_admin_only(client: TestClient):
    demo = client.get("/api/admin/credentials/1/file", headers=login(client, "demo"))
    assert demo.status_code == 403
    reviewer = client.get("/api/admin/credentials/1/file", headers=login(client, "reviewer_en"))
    assert reviewer.status_code == 403
    admin = client.get("/api/admin/credentials/1/file", headers=login(client, "admin"))
    assert admin.status_code != 403


def test_production_settings_reject_dev_defaults():
    from app.config import Settings, validate_production_settings

    broken = Settings(
        app_env="production",
        jwt_secret="dev-medical-platform-secret",
        mysql_password="password",
        meili_url="",
        meili_api_key="dev-medseed-meili-key",
        translation_mode="stub",
        siliconflow_api_key="",
        cors_origins="",
    )
    try:
        validate_production_settings(broken)
    except RuntimeError as exc:
        message = str(exc)
    else:
        raise AssertionError("生产配置应拒绝开发默认值")
    assert "登录密钥" in message
    assert "数据库口令" in message
    assert "Meilisearch" in message
    assert "翻译配置" in message
    assert "站点域名" in message

    ready = Settings(
        app_env="production",
        jwt_secret="independent-production-jwt-secret",
        mysql_password="independent-db-password",
        meili_url="http://meili.internal:7700",
        meili_api_key="independent-meili-key",
        translation_mode="siliconflow",
        siliconflow_api_key="independent-translation-key",
        cors_origins="https://med.example",
    )
    validate_production_settings(ready)
    assert validate_production_settings(Settings(app_env="development")) is None


def test_production_search_does_not_scan_when_index_is_down(client: TestClient, monkeypatch):
    import app.api.search as search_api

    monkeypatch.setattr(search_api, "is_production", lambda: True)
    monkeypatch.setattr("app.services.search_index.index_available", lambda: False)
    response = client.get("/api/search", params={"q": "阿司匹林"})
    assert response.status_code == 503
