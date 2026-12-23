"""ASGI application shared by requests in one Vercel instance."""

from fastapi import FastAPI
from pydantic_settings import SettingsConfigDict, SettingsError

from app.core.config import Settings
from app.main import create_app


class EnvironmentSettings(Settings):
    model_config = SettingsConfigDict(env_file=None)


def build_app() -> FastAPI:
    try:
        settings = EnvironmentSettings()
    except ValueError, TypeError, SettingsError:
        raise RuntimeError("Invalid ASGI environment configuration") from None
    return create_app(settings)


app = build_app()
