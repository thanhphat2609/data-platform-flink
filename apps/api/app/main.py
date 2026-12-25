"""The API server. Start it with: uvicorn app.main:app"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse

from .api import (
    advice,
    alerts,
    audit,
    auth,
    batch_jobs,
    batch_runs,
    cluster,
    connections,
    functions,
    health,
    ingestions,
    job_actions,
    jobs,
    lake,
    people,
    queries,
    reviews,
    tables,
    trials,
    worksheets,
)
from .config import Settings
from .connections.secrets import Unreadable
from .db.session import migrate
from .flink.errors import FlinkError
from .lake.catalog import LakeError
from .queries.runner import close_forgotten
from .services import Services
from .tables.topics import KafkaDown
from .users.first_admin import create_first_admin


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()  # type: ignore[call-arg]  # from the environment
    migrate(settings.database_url)
    services = app.state.services = Services(settings)
    with services.sessions() as db:
        create_first_admin(db, settings.admin_email, settings.admin_password)
        close_forgotten(db)
    services.start()
    yield
    await services.close()


app = FastAPI(title="Data Platform Flink", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
api = APIRouter(prefix="/api/v1")
running = (jobs, job_actions, trials, ingestions, batch_jobs, batch_runs)
building = (connections, functions, tables, worksheets, queries, *running)
operating = (people, reviews, alerts, audit, health, advice, lake, cluster)
for part in (auth, *building, *operating):
    api.include_router(part.router)


@api.get("/health", tags=["health"])
def is_alive() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(api)


@app.exception_handler(FlinkError)
async def flink_error(_: Request, error: FlinkError) -> JSONResponse:
    return JSONResponse({"detail": error.message}, status_code=422 if error.from_statement else 503)


@app.exception_handler(LakeError)
async def lake_error(_: Request, error: LakeError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=422 if error.refused else 503)


@app.exception_handler(KafkaDown)
async def kafka_down(_: Request, error: KafkaDown) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=503)


@app.exception_handler(Unreadable)
async def password_unreadable(_: Request, error: Unreadable) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=422)
