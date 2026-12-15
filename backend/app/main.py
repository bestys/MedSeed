from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    activity,
    approvals,
    articles,
    auth,
    credentials,
    dashboard,
    search,
    settings as settings_api,
    themes,
    translation_errors,
    users,
)
from app.config import allowed_origins, is_production, settings, validate_production_settings
from app.database import Base, SessionLocal, engine, ensure_database, ensure_schema
from app.seed import ensure_drug_aliases, ensure_locales, seed_if_empty


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_production_settings()
    if is_production():
        from app.services.search_index import index_available

        if not index_available():
            raise RuntimeError("生产配置不能启动：Meilisearch 未就绪")
    ensure_database()
    Base.metadata.create_all(bind=engine)
    ensure_schema()
    db = SessionLocal()
    try:
        seed_if_empty(db)
        ensure_locales(db)
        ensure_drug_aliases(db)
        from app.services.search_index import reindex_if_needed

        reindex_if_needed(db)
    finally:
        db.close()
    yield


app = FastAPI(title="四川民族地区药学科普平台", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(settings),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(users.reviewer_router)
app.include_router(credentials.router)
app.include_router(credentials.upload_router)
app.include_router(search.router)
app.include_router(themes.router)
app.include_router(articles.router)
app.include_router(approvals.router)
app.include_router(dashboard.router)
app.include_router(activity.router)
app.include_router(translation_errors.router)
app.include_router(settings_api.router)


@app.get("/api/health")
def health():
    return {"ok": True}
