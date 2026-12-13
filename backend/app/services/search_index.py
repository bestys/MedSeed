import time

import httpx
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import SessionLocal
from app.models import LOCALES, Article, DrugAlias

INDEX_UID = "articles"
_CACHE_SECONDS = 15
_state = {"ok": None, "at": 0.0, "prepared": False, "indexed": False}


def index_available() -> bool:
    url = (settings.meili_url or "").rstrip("/")
    if not url:
        return False
    now = time.monotonic()
    if _state["ok"] is not None and now - _state["at"] < _CACHE_SECONDS:
        return bool(_state["ok"])
    try:
        response = httpx.get(f"{url}/health", headers=_headers(), timeout=httpx.Timeout(1.0, connect=0.3))
        ok = response.status_code == 200 and response.json().get("status") == "available"
    except (httpx.HTTPError, ValueError):
        ok = False
    _remember(ok)
    return ok


def mark_down() -> None:
    _remember(False)


def prepare_index() -> None:
    if _state["prepared"]:
        return
    _request("POST", "/indexes", {"uid": INDEX_UID, "primaryKey": "id"}, allow_conflict=True)
    words = _dictionary_words()
    _request(
        "PATCH",
        f"/indexes/{INDEX_UID}/settings",
        {
            "searchableAttributes": _searchable_attributes(),
            "localizedAttributes": [
                {"locales": ["cmn"], "attributePatterns": ["title", "body", "aliases"]},
                {"locales": ["eng"], "attributePatterns": ["title_en", "body_en"]},
            ],
            "dictionary": words,
        },
    )
    _state["prepared"] = True


def reindex_if_needed(db: Session) -> None:
    if _state["indexed"] or not index_available():
        return
    try:
        prepare_index()
        articles = (
            db.query(Article)
            .options(joinedload(Article.translations))
            .filter(Article.status == "published")
            .all()
        )
        aliases = _aliases_by_generic(db)
        if articles:
            _request(
                "POST",
                f"/indexes/{INDEX_UID}/documents",
                [_document(article, aliases) for article in articles],
            )
        _state["indexed"] = True
    except (httpx.HTTPError, RuntimeError, TimeoutError, ValueError):
        mark_down()


def search_ids(query: str, locale: str = "zh", limit: int = 50) -> list[int]:
    attributes = ["title", "body", "aliases"]
    if locale and locale != "zh":
        attributes.extend([f"title_{locale}", f"body_{locale}"])
    payload = _request(
        "POST",
        f"/indexes/{INDEX_UID}/search",
        {"q": query, "limit": limit, "attributesToSearchOn": attributes},
        wait=False,
    )
    ids = []
    for hit in payload.get("hits") or []:
        try:
            ids.append(int(hit["id"]))
        except (KeyError, TypeError, ValueError):
            continue
    return ids


def sync_article_index(article_id: int) -> None:
    if not index_available():
        return
    db = SessionLocal()
    try:
        prepare_index()
        article = (
            db.query(Article)
            .options(joinedload(Article.translations))
            .filter(Article.id == article_id)
            .first()
        )
        if article is None or article.status != "published":
            _request("DELETE", f"/indexes/{INDEX_UID}/documents/{article_id}", allow_missing=True)
            return
        _request(
            "POST",
            f"/indexes/{INDEX_UID}/documents",
            [_document(article, _aliases_by_generic(db))],
        )
        _state["indexed"] = True
    except (httpx.HTTPError, RuntimeError, TimeoutError):
        mark_down()
    finally:
        db.close()


def _remember(ok: bool) -> None:
    _state["ok"] = ok
    _state["at"] = time.monotonic()
    if not ok:
        _state["prepared"] = False


def _headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if settings.meili_api_key:
        headers["Authorization"] = f"Bearer {settings.meili_api_key}"
    return headers


def _searchable_attributes() -> list[str]:
    fields = ["title", "body", "aliases"]
    for locale in LOCALES:
        fields.append(f"title_{locale}")
        fields.append(f"body_{locale}")
    return fields


def _aliases_by_generic(db: Session) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for row in db.query(DrugAlias).all():
        grouped.setdefault(row.generic_name, []).append(row.alias)
    return grouped


def _dictionary_words() -> list[str]:
    db = SessionLocal()
    try:
        words = set()
        for row in db.query(DrugAlias).all():
            if row.generic_name:
                words.add(row.generic_name)
            if row.alias:
                words.add(row.alias)
        return sorted(words)
    finally:
        db.close()


def _document(article: Article, aliases: dict[str, list[str]]) -> dict:
    source = f"{article.title}\n{article.body}"
    names = []
    for generic, alias_list in aliases.items():
        if generic and generic in source:
            names.extend(alias_list)
    doc = {
        "id": article.id,
        "title": article.title,
        "body": article.body,
        "aliases": " ".join(dict.fromkeys(names)),
        "category": article.category,
    }
    for row in article.translations:
        visible = row.status in ("pending_review", "approved") and (row.title or row.body)
        doc[f"title_{row.locale}"] = (row.title or "") if visible else ""
        doc[f"body_{row.locale}"] = (row.body or "") if visible else ""
        doc[f"for_reference_{row.locale}"] = bool(visible and row.status != "approved")
    return doc


def _request(
    method: str,
    path: str,
    body: dict | list | None = None,
    *,
    allow_conflict: bool = False,
    allow_missing: bool = False,
    wait: bool = True,
) -> dict:
    url = f"{(settings.meili_url or '').rstrip('/')}{path}"
    response = httpx.request(
        method,
        url,
        headers=_headers(),
        json=body,
        timeout=httpx.Timeout(3.0, connect=0.3),
    )
    if allow_conflict and response.status_code in (400, 409):
        return {}
    if allow_missing and response.status_code == 404:
        return {}
    if response.status_code >= 400:
        raise RuntimeError(f"Meilisearch {method} {path} -> {response.status_code}")
    payload = response.json() if response.content else {}
    if wait and isinstance(payload, dict) and payload.get("taskUid") is not None:
        _wait_task(int(payload["taskUid"]))
    return payload if isinstance(payload, dict) else {}


def _wait_task(task_uid: int) -> None:
    deadline = time.monotonic() + 3
    url = f"{(settings.meili_url or '').rstrip('/')}/tasks/{task_uid}"
    while time.monotonic() < deadline:
        response = httpx.get(url, headers=_headers(), timeout=httpx.Timeout(2.0, connect=0.3))
        if response.status_code >= 400:
            raise RuntimeError(f"Meilisearch task {task_uid} -> {response.status_code}")
        status = response.json().get("status")
        if status == "succeeded":
            return
        if status in ("failed", "canceled"):
            raise RuntimeError(f"Meilisearch task {task_uid} {status}")
        time.sleep(0.05)
    raise TimeoutError(f"Meilisearch task {task_uid} timed out")
