import secrets
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from twiggy.db import get_session
from twiggy.models import AuthSession, User

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
Database = Annotated[Session, Depends(get_session)]
passwords = PasswordHasher()
bearer = HTTPBearer()


class Credentials(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=8, max_length=128)


class Token(BaseModel):
    token: str


class Identity(BaseModel):
    id: int
    email: str | None


def token_digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def issue_token(db: Session, user_id: int) -> Token:
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=token_digest(token),
            user_id=user_id,
            expires_at=datetime.now(UTC) + timedelta(days=30),
        )
    )
    db.commit()
    return Token(token=token)


def current_session(
    db: Database, credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]
) -> AuthSession:
    session = db.get(AuthSession, token_digest(credentials.credentials))
    if session is None or session.expires_at <= datetime.now(UTC):
        raise HTTPException(
            401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"}
        )
    return session


def current_user(session: Annotated[AuthSession, Depends(current_session)]) -> User:
    return session.user


CurrentUser = Annotated[User, Depends(current_user)]


@router.post("/signup", status_code=201)
def signup(credentials: Credentials, db: Database) -> Token:
    statement = (
        insert(User)
        .values(
            email=credentials.email.lower(),
            password_hash=passwords.hash(credentials.password.get_secret_value()),
        )
        .on_conflict_do_nothing(index_elements=[User.email])
        .returning(User.id)
    )
    user_id = db.scalar(statement)
    if user_id is None:
        raise HTTPException(409, "Email already registered")
    return issue_token(db, user_id)


@router.post("/login")
def login(credentials: Credentials, db: Database) -> Token:
    user = db.scalar(select(User).where(User.email == credentials.email.lower()))
    password = credentials.password.get_secret_value()
    if user is None or user.password_hash is None:
        passwords.hash(password)  # Keep failed logins comparable in cost.
        raise HTTPException(401, "Invalid email or password")
    try:
        passwords.verify(user.password_hash, password)
    except VerifyMismatchError:
        raise HTTPException(401, "Invalid email or password") from None
    return issue_token(db, user.id)


@router.get("/me")
def me(user: CurrentUser) -> Identity:
    return Identity(id=user.id, email=user.email)


@router.post("/logout", status_code=204)
def logout(
    db: Database, session: Annotated[AuthSession, Depends(current_session)]
) -> None:
    db.delete(session)
    db.commit()
