from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse

from app.core.config import get_settings
from app.core import mailer
from app.core.ratelimit import (
    check_login_allowed,
    clear_login_failures,
    limit_by_ip,
    limiter,
    record_login_failure,
)
from app.core.deps import CurrentUser, DbSession
import uuid

from app.modules.auth import google, privacy, service
from app.modules.auth.models import User
from app.modules.auth.schemas import (
    ChangePasswordIn,
    DeleteAccountIn,
    ForgotPasswordIn,
    LoginIn,
    MeOut,
    ProfileIn,
    ProvidersOut,
    RegisterIn,
    ResetPasswordIn,
    SessionOut,
    TokenOut,
    UserOut,
)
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


@router.post(
    "/register",
    response_model=TokenOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_by_ip("register"))],
)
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


@router.post("/login", response_model=TokenOut, dependencies=[Depends(limit_by_ip("login"))])
async def login(
    payload: LoginIn, request: Request, response: Response, session: DbSession
) -> TokenOut:
    email = service.normalize_email(payload.email)
    check_login_allowed(email)
    try:
        user = await service.authenticate(session, email, payload.password)
    except service.InvalidCredentials:
        record_login_failure(email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.") from None
    clear_login_failures(email)
    tokens = await service.issue_tokens(session, user, _user_agent(request))
    await privacy.purge_expired(session)
    await session.commit()
    _set_refresh_cookie(response, tokens)
    return _token_out(user, tokens)


@router.post("/refresh", response_model=TokenOut, dependencies=[Depends(limit_by_ip("refresh"))])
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


@router.post(
    "/change-password",
    response_model=TokenOut,
    dependencies=[Depends(limit_by_ip("change-password"))],
    summary="Troca a senha e encerra as sessões nos outros dispositivos",
)
async def change_password(
    payload: ChangePasswordIn, request: Request, response: Response, user: CurrentUser, session: DbSession
) -> TokenOut:
    key = f"password:{user.id}"
    check_login_allowed(key)
    try:
        await service.change_password(session, user, payload.current_password, payload.new_password)
    except service.InvalidCredentials:
        record_login_failure(key)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta.") from None
    clear_login_failures(key)
    tokens = await service.issue_tokens(session, user, _user_agent(request))
    await session.commit()
    _set_refresh_cookie(response, tokens)
    return _token_out(user, tokens)


# ----------------------------------------------------------- provedores


@router.get("/providers", response_model=ProvidersOut, summary="Quais formas de entrar estão ativas")
async def providers() -> ProvidersOut:
    return ProvidersOut(
        google=google.enabled(), password_reset_email=mailer.configured(), app_url=get_settings().app_url
    )


# ------------------------------------------------------ esqueci a senha

FORGOT_MESSAGE = "Se existir uma conta com esse e-mail, enviamos um link para criar uma nova senha."


def _reset_email(name: str, link: str) -> tuple[str, str]:
    first = name.split(" ")[0]
    text = (
        f"Olá, {first}!\n\nRecebemos um pedido para redefinir a senha do Porquinho.\n"
        f"Crie uma nova senha por este link (vale 30 minutos e uma única vez):\n{link}\n\n"
        "Se não foi você, ignore este e-mail — sua senha continua a mesma."
    )
    html = (
        f"<p>Olá, {first}!</p><p>Recebemos um pedido para redefinir a senha do <strong>Porquinho</strong>.</p>"
        f'<p><a href="{link}" style="background:#d42a63;color:#fff;padding:10px 16px;border-radius:10px;'
        f'text-decoration:none;font-weight:600">Criar nova senha</a></p>'
        "<p>O link vale 30 minutos e funciona uma única vez.</p>"
        "<p style=\"color:#71717a\">Se não foi você, ignore este e-mail — sua senha continua a mesma.</p>"
    )
    return text, html


@router.post("/forgot-password", dependencies=[Depends(limit_by_ip("forgot"))],
             summary="Envia o link de redefinição (sempre responde igual, exista ou não a conta)")
async def forgot_password(payload: ForgotPasswordIn, session: DbSession) -> dict[str, str]:
    email = service.normalize_email(payload.email)
    # Até 3 links por e-mail a cada 15 minutos; acima disso ignora em silêncio.
    if limiter.hit(f"reset:{email}", 3, 15 * 60.0) is None:
        found = await service.create_reset_token(session, email)
        if found is not None:
            user, raw = found
            await session.commit()
            link = f"{get_settings().app_url}/redefinir-senha?token={raw}"
            text, html = _reset_email(user.name, link)
            await mailer.send(user.email, user.name, "Redefinir sua senha do Porquinho", text, html)
    return {"message": FORGOT_MESSAGE}


@router.post("/reset-password", response_model=TokenOut, dependencies=[Depends(limit_by_ip("reset"))],
             summary="Cria a nova senha a partir do link e já entra")
async def reset_password(
    payload: ResetPasswordIn, request: Request, response: Response, session: DbSession
) -> TokenOut:
    try:
        user = await service.reset_password(session, payload.token, payload.new_password)
    except service.InvalidResetToken:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Link inválido ou expirado. Peça um novo em “Esqueci minha senha”."
        ) from None
    clear_login_failures(user.email)
    tokens = await service.issue_tokens(session, user, _user_agent(request))
    await session.commit()
    _set_refresh_cookie(response, tokens)
    return _token_out(user, tokens)


# ---------------------------------------------------------------- Google


def _app_redirect(path: str) -> RedirectResponse:
    response = RedirectResponse(f"{get_settings().app_url}{path}", status_code=302)
    response.delete_cookie(google.STATE_COOKIE, path=google.STATE_COOKIE_PATH)
    return response


@router.get("/google/start", dependencies=[Depends(limit_by_ip("google"))], summary="Inicia o login com Google")
async def google_start(next: str | None = None) -> RedirectResponse:  # noqa: A002
    if not google.enabled():
        return _app_redirect("/login?erro=google-desativado")
    url, state_cookie = google.start(next)
    response = RedirectResponse(url, status_code=302)
    response.set_cookie(
        google.STATE_COOKIE, state_cookie, max_age=600, httponly=True, secure=get_settings().cookie_secure,
        samesite="lax", path=google.STATE_COOKIE_PATH,
    )
    return response


@router.get("/google/callback", summary="Retorno do Google")
async def google_callback(
    request: Request,
    session: DbSession,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    oauth_cookie: Annotated[str | None, Cookie(alias=google.STATE_COOKIE)] = None,
) -> RedirectResponse:
    if error or not code:
        return _app_redirect("/login?erro=google-cancelado")
    try:
        verifier, next_path = google.read_state(oauth_cookie, state)
        identity = await google.exchange(code, verifier)
        user = await service.login_with_google(
            session, identity.sub, identity.email, identity.name, identity.email_verified
        )
    except (google.GoogleError, service.GoogleAccountError):
        return _app_redirect("/login?erro=google")
    tokens = await service.issue_tokens(session, user, _user_agent(request))
    await session.commit()
    response = _app_redirect(next_path)
    _set_refresh_cookie(response, tokens)
    return response


# ------------------------------------------------- privacidade (LGPD, art. 18)


@router.patch("/me", response_model=UserOut, summary="Corrigir o nome e escolher lembretes por e-mail")
async def update_me(payload: ProfileIn, user: CurrentUser, session: DbSession) -> UserOut:
    await privacy.update_profile(session, user, payload.name, payload.notify_email)
    await session.commit()
    return UserOut.model_validate(user)


@router.post("/accept-terms", status_code=status.HTTP_204_NO_CONTENT, summary="Aceitar a versão atual dos termos")
async def accept_terms(user: CurrentUser, session: DbSession) -> Response:
    await privacy.accept_terms(session, user)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/data.json", summary="Cópia dos dados da sua conta")
async def my_data(user: CurrentUser, session: DbSession) -> JSONResponse:
    data = await privacy.export_account(session, user)
    return JSONResponse(data, headers={"Content-Disposition": 'attachment; filename="porquinho-minha-conta.json"'})


@router.get("/sessions", response_model=list[SessionOut], summary="Aparelhos conectados")
async def sessions(user: CurrentUser, session: DbSession, refresh_token: RefreshCookie = None) -> list[SessionOut]:
    return [SessionOut(**s) for s in await privacy.list_sessions(session, user, refresh_token)]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Desconectar um aparelho")
async def revoke(session_id: uuid.UUID, user: CurrentUser, session: DbSession) -> Response:
    await privacy.revoke_session(session, user, session_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/delete-account", status_code=status.HTTP_204_NO_CONTENT,
             dependencies=[Depends(limit_by_ip("delete-account"))], summary="Excluir a conta e os dados")
async def delete_account(payload: DeleteAccountIn, user: CurrentUser, session: DbSession) -> Response:
    await privacy.delete_account(session, user, payload.password, payload.confirm_email)
    await session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_refresh_cookie(response)
    return response
