from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from twiggy.auth import router as auth_router
from twiggy.cart import router as cart_router
from twiggy.catalogue import router as catalogue_router
from twiggy.db import get_engine
from twiggy.genie import mount_genie
from twiggy.groups import router as groups_router
from twiggy.orders import router as orders_router
from twiggy.profiles import router as profile_router
from twiggy.voice import router as voice_router
from twiggy.suggestions import router as suggestions_router
from twiggy_mcp.server import mount_mcp


async def validation_error(request, exc: RequestValidationError):
    # FastAPI's default validation response can echo passwords and tokens.
    errors = [{"loc": err["loc"], "msg": err["msg"]} for err in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


def health() -> dict[str, str]:
    return {"status": "ok"}


def database_health() -> dict[str, str]:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok"}


def create_app() -> FastAPI:
    app = FastAPI(title="Twiggy Genie")
    app.add_exception_handler(RequestValidationError, validation_error)
    app.get("/health")(health)
    app.get("/health/db")(database_health)
    app.include_router(auth_router)
    app.include_router(profile_router)
    app.include_router(catalogue_router)
    app.include_router(cart_router)
    app.include_router(orders_router)
    app.include_router(voice_router)
    app.include_router(groups_router)
    app.include_router(suggestions_router)
    mount_mcp(app)
    mount_genie(app)
    dist = Path(__file__).parent / "frontend" / "dist"
    if (dist / "index.html").is_file():

        def web_app():
            return FileResponse(dist / "index.html")

        for path in ("/", "/genie", "/menu", "/orders", "/profile", "/group"):
            app.get(path, include_in_schema=False)(web_app)
        app.mount("/", StaticFiles(directory=dist), name="static")
    return app


app = create_app()
