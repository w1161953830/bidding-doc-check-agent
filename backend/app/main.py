from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


class Health(BaseModel):
    status: Literal["ok"]
    mode: Literal["local"]
    version: str


def create_app(dist: Path = DIST) -> FastAPI:
    service = FastAPI(
        title="采购文件核对助手", version="0.8.0", docs_url=None, redoc_url=None
    )

    @service.get("/api/v1/health", operation_id="health")
    def health() -> Health:
        return Health(status="ok", mode="local", version=service.version)

    if (dist / "index.html").is_file():
        service.mount("/assets", StaticFiles(directory=dist / "assets"))

        @service.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(
                dist / "index.html", headers={"Cache-Control": "no-cache"}
            )

    return service


app = create_app()
