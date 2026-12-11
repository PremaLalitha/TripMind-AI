"""FastAPI application entry point for AI Travel Sidekick."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import BASE_DIR, Settings, get_settings
from backend.database import init_db
from backend.routers.ai import router as ai_router
from backend.routers.auth import router as auth_router
from backend.routers.chat import router as chat_router
from backend.routers.feedback import router as feedback_router
from backend.routers.health import router as health_router
from backend.routers.memories import router as memories_router
from backend.routers.profile import router as profile_router
from backend.routers.trips import router as trips_router

FRONTEND_DIR = BASE_DIR / "frontend"
FRONTEND_INDEX = FRONTEND_DIR / "index.html"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite database tables on application startup."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Experience-based personalized travel planning assistant powered by "
            "FastAPI, SQLite, LangGraph, and local Llama models via Ollama."
        ),
        debug=settings.debug,
        lifespan=lifespan,
    )

    # Allow browser-based frontend pages to call this API
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register API routers
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(profile_router)
    application.include_router(ai_router)
    application.include_router(chat_router)
    application.include_router(trips_router)
    application.include_router(feedback_router)
    application.include_router(memories_router)

    # Serve static frontend assets (CSS, JS, pages)
    if FRONTEND_DIR.exists():
        application.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

    @application.get("/app", tags=["Frontend"], summary="Serve the web UI")
    def serve_frontend():
        """Serve the single-page web application shell."""
        return FileResponse(FRONTEND_INDEX)

    @application.get("/", tags=["Root"], summary="Serve web UI for browsers or API metadata for clients")
    def read_root(request: Request, current_settings: Settings = Depends(get_settings)):
        """Return the HTML web UI to browsers and JSON metadata to API clients."""
        accept = request.headers.get("accept", "")
        if "text/html" in accept and FRONTEND_INDEX.exists():
            return FileResponse(FRONTEND_INDEX)
        return JSONResponse(
            {
                "message": f"Welcome to {current_settings.app_name} API",
                "version": current_settings.app_version,
                "docs_url": "/docs",
                "health_url": "/api/health",
                "app_url": "/app",
            }
        )

    return application


app = create_app()
