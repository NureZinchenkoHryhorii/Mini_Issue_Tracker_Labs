from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.database import initialize
from app.routes import router
from app.services import IssueNotFound, StateConflict
from app.triage import TriageService, configured_triage

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "app.db"


def create_app(
    db_path: str | Path = DEFAULT_DB, *, triage_service: TriageService | None = None
) -> FastAPI:
    database_path = Path(db_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        initialize(database_path)
        yield

    app = FastAPI(title="Mini Issue Tracker", lifespan=lifespan)
    app.state.db_path = database_path
    app.state.triage = configured_triage() if triage_service is None else triage_service

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        details = [
            {"field": ".".join(map(str, item["loc"])), "reason": item["msg"]}
            for item in error.errors()
        ]
        return error_response(422, "VALIDATION_ERROR", "Некоректні вхідні дані", details)

    @app.exception_handler(IssueNotFound)
    async def issue_not_found(_: Request, __: IssueNotFound) -> JSONResponse:
        return error_response(404, "ISSUE_NOT_FOUND", "Заявку не знайдено", [])

    @app.exception_handler(StateConflict)
    async def state_conflict(_: Request, error: StateConflict) -> JSONResponse:
        return error_response(
            409, "STATE_CONFLICT", "Операція не дозволена в поточному стані",
            [{"field": error.field, "reason": error.reason}],
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router)
    return app


def error_response(
    status: int, code: str, message: str, details: list[dict[str, str]]
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"code": code, "message": message, "details": details},
    )


app = create_app()
