from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import auth, employees, health, reference
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.core.security import build_verifier
from app.db.session import make_engine, make_session_factory
from app.integrations.ad.factory import build_provisioner
from app.services.errors import ConflictError, NotFoundError


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging()

    app = FastAPI(title="Innovatech Employee Management Portal", version="0.2.0")

    # Everything environment-specific hangs off app.state so tests can swap pieces.
    app.state.settings = settings
    app.state.engine = make_engine(settings.database_url)
    app.state.session_factory = make_session_factory(app.state.engine)
    app.state.verifier = build_verifier(settings)
    app.state.provisioner = build_provisioner(settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(NotFoundError)
    async def _not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    async def _conflict(_: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    app.include_router(health.router)
    app.include_router(employees.router)
    app.include_router(reference.router)
    app.include_router(auth.me_router)
    if settings.auth_mode == "dev":
        app.include_router(auth.router)  # dev login exists only in dev mode

    return app


app = create_app()
