from contextlib import asynccontextmanager
from pathlib import Path
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

# Allow running this file directly:
#   PS C:\ai-doc-processor\backend> python main.py
if __package__ in (None, ""):
    project_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(project_root))

from backend.routes.documents import public_router as documents_public_router
from backend.routes.documents import router as documents_router
from backend.routes.pipeline import router as pipeline_router
from backend.db.session import init_db
from backend.utils.logging import setup_logging


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    setup_logging()

    app = FastAPI(
        title="AI Doc Processor",
        version="0.2.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(documents_router)
    app.include_router(documents_public_router)
    app.include_router(pipeline_router)

    @app.get("/", tags=["health"])
    def root() -> dict:
        return {"status": "ok", "service": "ai-doc-processor"}

    @app.get("/ui", include_in_schema=False)
    def ui_shortcut() -> RedirectResponse:
        return RedirectResponse(url="/app/")

    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    if frontend_dir.is_dir():
        app.mount(
            "/app",
            StaticFiles(directory=str(frontend_dir), html=True),
            name="frontend_ui",
        )

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)

