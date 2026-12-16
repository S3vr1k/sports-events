import hashlib
import hmac
import os
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

organizer_router = APIRouter(prefix="/organizer")
bearer = HTTPBearer(auto_error=False)
session_seconds = 3600


class OrganizerLogin(BaseModel):
    password: str = Field(min_length=1, max_length=256)


def organizer_password():
    password = os.getenv("ORGANIZER_PASSWORD", "")
    if not password:
        raise HTTPException(status_code=503, detail="Пароль организатора ещё не настроен")
    return password


def sign_session(password: str, session: str):
    return hmac.new(password.encode(), f"sports-events:{session}".encode(), hashlib.sha256).hexdigest()


def require_organizer(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials and len(credentials.credentials) < 200:
        password = organizer_password()
        parts = credentials.credentials.split(".")
        if len(parts) == 3:
            expires, nonce, signature = parts
            expected = sign_session(password, f"{expires}.{nonce}")
            if (
                expires.isascii() and expires.isdecimal() and len(expires) <= 12
                and int(expires) > time.time()
                and hmac.compare_digest(signature.encode(), expected.encode())
            ):
                return
    raise HTTPException(
        status_code=401, detail="Войдите как организатор",
        headers={"WWW-Authenticate": "Bearer"},
    )


@organizer_router.post("/login")
def login(data: OrganizerLogin, response: Response):
    password = organizer_password()
    if not secrets.compare_digest(data.password.encode(), password.encode()):
        raise HTTPException(status_code=401, detail="Неверный пароль организатора")
    session = f"{int(time.time()) + session_seconds}.{secrets.token_hex(16)}"
    response.headers["Cache-Control"] = "no-store"
    return {"token": f"{session}.{sign_session(password, session)}"}


@organizer_router.get("/session", dependencies=[Depends(require_organizer)])
def check_session():
    return {"authenticated": True}
