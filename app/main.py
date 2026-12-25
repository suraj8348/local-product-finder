"""FastAPI entry point for Local Product Finder."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import analytics, offers, requests, shops
from app.seed import seed_demo_data

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Path(settings.upload_folder).mkdir(parents=True, exist_ok=True)
    if settings.auto_create_tables:
        Base.metadata.create_all(bind=engine)
    if settings.auto_seed:
        with SessionLocal() as db:
            seed_demo_data(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    upload_dir = Path(settings.upload_folder)
    upload_dir.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Nearby store price/stock checker with confirmation timestamps and Power BI analytics exports.",
        lifespan=lifespan,
    )

    app.include_router(shops.router)
    app.include_router(requests.router)
    app.include_router(offers.router)
    app.include_router(analytics.router)

    @app.get("/api/health", tags=["Health"])
    def health():
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            dialect = db.bind.dialect.name if db.bind is not None else "unknown"
        return {"status": "ok", "database": dialect}

    @app.post("/api/demo/reset", tags=["Health"])
    def reset_demo():
        if not settings.allow_demo_reset:
            return JSONResponse(status_code=403, content={"detail": "Demo reset is disabled."})
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            seed_demo_data(db)
        return {"status": "reset", "message": "Demo data reloaded."}

    app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

        @app.get("/", include_in_schema=False)
        def serve_index():
            return FileResponse(STATIC_DIR / "index.html")

        @app.get("/favicon.ico", include_in_schema=False)
        def favicon():
            return Response(status_code=204)

    return app


app = create_app()
