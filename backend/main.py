import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .setup import register_setup
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import create_engine, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Mapped, Session, mapped_column
from .archive import Base, register
from .analysis import register_reviews

from .paths import HOME, ROOT


class Profile(Base):
    __tablename__ = "profile"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str]


class Settings(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    username: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")


def create_app(database: Path = HOME / "data" / "tempo.sqlite3"):
    engine = create_engine(f"sqlite:///{database}", connect_args={"check_same_thread": False})

    @asynccontextmanager
    async def lifespan(app):
        database.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name == "posix":
            if database.parent == HOME / "data":
                if database.parent.is_symlink():
                    raise RuntimeError("Use a private data directory.")
                database.parent.chmod(0o700)
            for suffix in ("", "-wal", "-shm", "-journal"):
                file = database.with_name(database.name + suffix)
                if file.is_symlink():
                    raise RuntimeError("Use a regular database file.")
                if not suffix:
                    file.touch(mode=0o600, exist_ok=True)
                if file.exists():
                    file.chmod(0o600)
        Base.metadata.create_all(engine)
        try:
            yield
        finally:
            await app.state.ai_setup.stop()
            app.state.ollama.close()
            engine.dispose()

    app = FastAPI(title="Tempo", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.session_token = secrets.token_urlsafe(32)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        origin = request.headers.get("origin")
        if (request.headers.get("sec-fetch-site") == "cross-site" or
                (origin and origin != str(request.base_url).rstrip("/"))):
            return JSONResponse({"detail": "Use the local Tempo window."}, status_code=403)
        if request.url.path.startswith("/api/"):
            auth = request.headers.get("authorization", "").encode()
            expected = ("Bearer " + app.state.session_token).encode()
            if not secrets.compare_digest(auth, expected):
                return JSONResponse({"detail": "Reopen Tempo to start a session."}, status_code=401,
                                    headers={"Cache-Control": "no-store"})
        response = await call_next(request)
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        )
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/profile")
    def profile() -> Settings | None:
        with Session(engine) as session:
            name = session.scalar(select(Profile.username).where(Profile.id == 1))
            return Settings(username=name) if name else None

    @app.put("/api/profile")
    def save(settings: Settings) -> Settings:
        with Session(engine) as session, session.begin():
            statement = insert(Profile).values(id=1, username=settings.username)
            session.execute(statement.on_conflict_do_update(
                index_elements=[Profile.id], set_={"username": settings.username}
            ))
        return settings

    register(app, engine, profile)
    register_reviews(app, engine, profile)
    register_setup(app, engine)
    dist = ROOT / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app()
