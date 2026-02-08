from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import os

from dotenv import load_dotenv

load_dotenv()


def _get_env(name: str, default: Optional[str] = None, required: bool = False) -> Optional[str]:
    value = os.getenv(name, default)
    if required and not value:
        raise RuntimeError(f"{name} is required but not set")
    return value


@dataclass(frozen=True)
class Settings:
    database_url: str
    secret_key: str
    algorithm: str
    access_token_expire_minutes: int
    vapid_private_key: Optional[str]
    vapid_subject: Optional[str]
    upload_dir: Path
    voice_upload_dir: Path


def _load_settings() -> Settings:
    upload_dir = Path(_get_env("UPLOAD_DIR", "uploads"))
    voice_upload_dir = Path(_get_env("VOICE_UPLOAD_DIR", str(upload_dir / "voice")))
    return Settings(
        database_url=_get_env("DATABASE_URL", required=True),
        secret_key=_get_env("SECRET_KEY", required=True),
        algorithm=_get_env("JWT_ALGORITHM", "HS256"),
        access_token_expire_minutes=int(_get_env("ACCESS_TOKEN_EXPIRE_MINUTES", "30")),
        vapid_private_key=_get_env("VAPID_PRIVATE_KEY"),
        vapid_subject=_get_env("VAPID_SUBJECT"),
        upload_dir=upload_dir,
        voice_upload_dir=voice_upload_dir,
    )


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = _load_settings()
    return _settings
