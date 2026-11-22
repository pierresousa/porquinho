from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession
from app.modules.auth import service
from app.modules.auth.models import User
from app.modules.auth.schemas import LoginIn, MeOut, RegisterIn, TokenOut, UserOut
from app.modules.workspaces.schemas import WorkspaceOut
from app.modules.workspaces.service import list_user_workspaces

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "porquinho_rt"
# O cookie só é enviado para as rotas de auth (não vai em toda requisição).
REFRESH_COOKIE_PATH = "/api/v1/auth"

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def _user_agent(request: Request) -> str | None:
    ua = request.headers.get("user-agent")
    return ua[:255] if ua else None


def _set_refresh_cookie(response: Response, tokens: service.IssuedTokens) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=tokens.refresh_token,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


def _token_out(user: User, tokens: service.IssuedTokens) -> TokenOut:
    return TokenOut(
        access_token=tokens.access_token,
        expires_in=tokens.expires_in,
        user=UserOut.model_validate(user),
    )


def _unauthorized(detail: str, clear_cookie: bool) -> JSONResponse:
    response = JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": detail})
    if clear_cookie:
        _clear_refresh_cookie(response)
    return response


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterIn, request: Request, response: Response, session: DbSession
) -> TokenOut:
    try:
        user = await service.register_user(session, payload.name, payload.email, payload.password)
    except service.EmailAlreadyRegistered:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este e-mail já está cadastrado.") from None
    tokens = await service.issue_tokens(session, user, _user_agent(request))
    await session.commit()
    _set_refresh_cookie(response, tokens)
    return _token_out(user, tokens)


@router.post("/login", response_model=TokenOut)
async def login(
    payload: LoginIn, request: Request, response: Response, session: DbSession
) -> TokenOut:
    try:
        user = await service.authenticate(session, payload.email, payload.password)
    except service.InvalidCredentials:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.") from None
    tokens = await service.issue_tokens(session, user, _user_agent(request))
    await session.commit()
    _set_refresh_cookie(response, tokens)
    return _token_out(user, tokens)


@router.post("/refresh", response_model=TokenOut)
async def refresh(
    request: Request, response: Response, session: DbSession, refresh_token: RefreshCookie = None
):
    if not refresh_token:
        return _unauthorized("Sessão expirada.", clear_cookie=False)
    try:
        user, tokens = await service.rotate_refresh_token(
            session, refresh_token, _user_agent(request)
        )
    except service.RefreshTokenRaced:
        return _unauthorized("Sessão renovada em outra aba. Tente novamente.", clear_cookie=False)
    except service.InvalidRefreshToken:
        return _unauthorized("Sessão expirada.", clear_cookie=True)
    await session.commit()
    _set_refresh_cookie(response, tokens)
    return _token_out(user, tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(session: DbSession, refresh_token: RefreshCookie = None) -> Response:
    if refresh_token:
        await service.revoke_refresh_token(session, refresh_token)
        await session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_refresh_cookie(response)
    return response


@router.get("/me", response_model=MeOut)
async def me(user: CurrentUser, session: DbSession) -> MeOut:
    rows = await list_user_workspaces(session, user.id)
    return MeOut(
        user=UserOut.model_validate(user),
        workspaces=[WorkspaceOut.build(ws, role) for ws, role in rows],
    )
