import secrets
from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.application.accounts import Accounts, Actor
from app.core.config import get_settings
from app.core.errors import AccessError
from app.integrations.storage.database import Database


@lru_cache
def get_accounts() -> Accounts:
    settings = get_settings()
    database = Database(settings.database_path)
    database.migrate()
    return Accounts(database, settings.session_hours)


def check_origin(request: Request) -> None:
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin and origin not in get_settings().frontend_origins:
            raise AccessError(403, "Недопустимый источник запроса.")


def require_actor(
    request: Request, accounts: Annotated[Accounts, Depends(get_accounts)]
) -> Actor:
    check_origin(request)
    actor = accounts.actor(request.cookies.get(get_settings().session_cookie))
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        csrf = request.headers.get("x-csrf-token", "")
        if not csrf or not secrets.compare_digest(
            csrf.encode(), actor.csrf_token.encode()
        ):
            raise AccessError(403, "Обновите страницу и повторите запрос.")
    return actor


ActorDep = Annotated[Actor, Depends(require_actor)]
AccountsDep = Annotated[Accounts, Depends(get_accounts)]
router = APIRouter(dependencies=[Depends(check_origin)])


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)


class Registration(Credentials):
    model_config = ConfigDict(extra="forbid")


class Recovery(Credentials):
    recovery_code: str = Field(min_length=20, max_length=200)


class GrantRequest(BaseModel):
    enabled: bool


def peer(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/auth/register", status_code=201)
def register(
    payload: Registration, request: Request, accounts: AccountsDep
) -> dict[str, str]:
    accounts.throttle(peer(request), payload.username)
    code = accounts.register(payload.username, payload.password)
    return {"recovery_code": code}


@router.post("/auth/login")
def login(
    payload: Credentials, request: Request, response: Response, accounts: AccountsDep
) -> dict[str, Any]:
    accounts.throttle(peer(request), payload.username)
    token = accounts.login(payload.username, payload.password)
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie,
        token,
        httponly=True,
        secure=settings.session_secure,
        samesite="lax",
        max_age=settings.session_hours * 3600,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return accounts.workspace(accounts.actor(token))


@router.get("/auth/me")
def me(actor: ActorDep, accounts: AccountsDep, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    return accounts.workspace(actor)


@router.post("/auth/logout")
def logout(
    request: Request, response: Response, actor: ActorDep, accounts: AccountsDep
) -> dict[str, bool]:
    del actor
    settings = get_settings()
    accounts.logout(request.cookies[settings.session_cookie])
    response.delete_cookie(settings.session_cookie, path="/")
    return {"ok": True}


@router.post("/auth/recover")
def recover(
    payload: Recovery, request: Request, accounts: AccountsDep
) -> dict[str, str]:
    accounts.throttle(peer(request), payload.username)
    return {
        "recovery_code": accounts.recover(
            payload.username, payload.recovery_code.strip(), payload.password
        )
    }


@router.get("/admin")
def admin_data(actor: ActorDep, accounts: AccountsDep) -> dict[str, Any]:
    return accounts.admin_data(actor)


@router.put("/admin/users/{user_id}/active")
def set_user_active(
    user_id: str, payload: GrantRequest, actor: ActorDep, accounts: AccountsDep
) -> dict[str, bool]:
    accounts.admin(actor)
    if user_id == actor.id:
        raise AccessError(403, "Нельзя заблокировать себя.")
    with accounts.db.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone():
            raise AccessError(404, "Пользователь не найден.")
        db.execute(
            "UPDATE users SET active=? WHERE id=?", (int(payload.enabled), user_id)
        )
        if not payload.enabled:
            db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        accounts.audit(
            db,
            actor.id,
            None,
            "user_status_changed",
            {"user_id": user_id, "enabled": payload.enabled},
        )
    return {"ok": True}
