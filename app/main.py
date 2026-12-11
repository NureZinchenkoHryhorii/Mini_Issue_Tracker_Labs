from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.database import initialize

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "app.db"


def create_app(db_path: str | Path = DEFAULT_DB) -> FastAPI:
    database_path = Path(db_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        initialize(database_path)
        yield

    app = FastAPI(title="Mini Issue Tracker", lifespan=lifespan)
    app.state.db_path = database_path

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
