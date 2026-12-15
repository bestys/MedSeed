from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "password"
    mysql_database: str = "medical"

    app_env: str = "development"
    cors_origins: str = ""

    jwt_secret: str = "dev-medical-platform-secret"
    jwt_expire_minutes: int = 60 * 24 * 7
    jwt_algorithm: str = "HS256"

    siliconflow_api_key: str = ""
    siliconflow_base_url: str = "https://api.siliconflow.cn/v1"
    siliconflow_model: str = "Qwen/Qwen2.5-72B-Instruct"
    translation_mode: str = "stub"

    meili_url: str = "http://127.0.0.1:7700"
    meili_api_key: str = "dev-medseed-meili-key"

    @property
    def upload_dir(self) -> Path:
        return ROOT_DIR / "uploads"

    @property
    def database_url(self) -> str:
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            "?charset=utf8mb4"
        )


settings = Settings()

DEV_JWT_SECRETS = {"dev-medical-platform-secret", "change-me-in-production"}
DEV_MYSQL_PASSWORDS = {"", "password"}
DEV_MEILI_KEYS = {"", "dev-medseed-meili-key"}
LOCAL_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
]


def is_production(current: Settings | None = None) -> bool:
    current = current or settings
    return (current.app_env or "").strip().lower() == "production"


def configured_origins(current: Settings | None = None) -> list[str]:
    current = current or settings
    return [item.strip() for item in (current.cors_origins or "").split(",") if item.strip()]


def allowed_origins(current: Settings | None = None) -> list[str]:
    current = current or settings
    configured = configured_origins(current)
    if is_production(current):
        return configured
    return configured or LOCAL_ORIGINS


def validate_production_settings(current: Settings | None = None) -> None:
    current = current or settings
    if not is_production(current):
        return
    problems: list[str] = []
    if current.jwt_secret.strip() in DEV_JWT_SECRETS:
        problems.append("登录密钥仍是开发默认值")
    if current.mysql_password.strip() in DEV_MYSQL_PASSWORDS:
        problems.append("数据库口令仍是开发默认值")
    if not (current.meili_url or "").strip() or current.meili_api_key.strip() in DEV_MEILI_KEYS:
        problems.append("缺少 Meilisearch 配置")
    mode = (current.translation_mode or "").strip().lower()
    if mode != "siliconflow" or not (current.siliconflow_api_key or "").strip():
        problems.append("缺少翻译配置")
    if not configured_origins(current):
        problems.append("缺少允许访问的站点域名")
    if problems:
        raise RuntimeError("生产配置不能启动：" + "；".join(problems))
