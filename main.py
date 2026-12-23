from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from twiggy.auth import router as auth_router
from twiggy.cart import router as cart_router
from twiggy.catalogue import router as catalogue_router
from twiggy.db import get_engine
from twiggy.orders import router as orders_router
from twiggy.profiles import router as profile_router

app = FastAPI(title="Twiggy Genie")
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(catalogue_router)
app.include_router(cart_router)
app.include_router(orders_router)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc: RequestValidationError):
    # FastAPI's default validation response can echo passwords and tokens.
    errors = [{"loc": err["loc"], "msg": err["msg"]} for err in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/db")
def database_health() -> dict[str, str]:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok"}
