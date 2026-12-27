from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import (
    admin_users,
    auth,
    contacts,
    health,
    insights,
    jobs,
    profiles,
    replies,
    searches,
    today,
)
from app.api.v1 import settings as settings_router
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import register_exception_handlers
from app.services.job_runner import job_runner


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    with SessionLocal() as db:
        job_runner.recover_stale_jobs(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(jobs.router, prefix=settings.api_v1_prefix)
    app.include_router(auth.router, prefix=settings.api_v1_prefix)
    app.include_router(profiles.router, prefix=settings.api_v1_prefix)
    app.include_router(admin_users.router, prefix=settings.api_v1_prefix)
    app.include_router(searches.router, prefix=settings.api_v1_prefix)
    app.include_router(contacts.router, prefix=settings.api_v1_prefix)
    app.include_router(settings_router.router, prefix=settings.api_v1_prefix)
    app.include_router(replies.router, prefix=settings.api_v1_prefix)
    app.include_router(today.router, prefix=settings.api_v1_prefix)
    app.include_router(insights.router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
