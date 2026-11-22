import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    password_needs_rehash,
    verify_password,
)
from app.modules.auth.models import RefreshToken, User
from app.modules.workspaces.service import create_personal_workspace


class EmailAlreadyRegistered(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class InvalidRefreshToken(Exception):
    pass


class RefreshTokenRaced(InvalidRefreshToken):
    """Token acabou de ser rotacionado por outra aba/requisição.

    Não é tratado como roubo e o cookie do cliente NÃO deve ser apagado
    (ele provavelmente já contém o token novo).
    """


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    expires_in: int
    refresh_token: str
    refresh_expires_at: datetime


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def register_user(session: AsyncSession, name: str, email: str, password: str) -> User:
    email = normalize_email(email)
    if await session.scalar(select(User.id).where(User.email == email)) is not None:
        raise EmailAlreadyRegistered

    user = User(name=name.strip(), email=email, password_hash=hash_password(password))
    session.add(user)
    try:
        await session.flush()
    except IntegrityError:  # cadastro concorrente com o mesmo e-mail
        await session.rollback()
        raise EmailAlreadyRegistered from None

    await create_personal_workspace(session, user.id)
    return user


async def authenticate(session: AsyncSession, email: str, password: str) -> User:
    user = await session.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None:
        verify_password(DUMMY_PASSWORD_HASH, password)  # tempo de resposta constante
        raise InvalidCredentials
    if not verify_password(user.password_hash, password):
        raise InvalidCredentials
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    return user


async def issue_tokens(
    session: AsyncSession,
    user: User,
    user_agent: str | None,
    family_id: uuid.UUID | None = None,
) -> IssuedTokens:
    settings = get_settings()
    access_token, expires_in = create_access_token(user.id)
    raw_refresh = new_refresh_token()
    refresh_expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_days)
    session.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id or uuid.uuid4(),
            token_hash=hash_token(raw_refresh),
            user_agent=user_agent,
            expires_at=refresh_expires_at,
        )
    )
    await session.flush()
    return IssuedTokens(access_token, expires_in, raw_refresh, refresh_expires_at)


async def rotate_refresh_token(
    session: AsyncSession, raw_token: str, user_agent: str | None
) -> tuple[User, IssuedTokens]:
    """Troca um refresh token válido por um novo par de tokens (rotação).

    Reapresentar um token já rotacionado fora da janela de tolerância revoga
    toda a família (todas as sessões derivadas daquele login).
    """
    settings = get_settings()
    now = datetime.now(UTC)
    token = await session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(raw_token))
        .with_for_update()
    )
    if token is None:
        raise InvalidRefreshToken

    if token.revoked_at is not None:
        if (now - token.revoked_at).total_seconds() <= settings.refresh_reuse_grace_seconds:
            raise RefreshTokenRaced
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == token.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await session.commit()
        raise InvalidRefreshToken

    if token.expires_at <= now:
        raise InvalidRefreshToken

    user = await session.get(User, token.user_id)
    if user is None:
        raise InvalidRefreshToken

    token.revoked_at = now
    tokens = await issue_tokens(session, user, user_agent, family_id=token.family_id)
    return user, tokens


async def revoke_refresh_token(session: AsyncSession, raw_token: str) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(raw_token), RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def change_password(session: AsyncSession, user: User, current: str, new: str) -> None:
    """Troca a senha e encerra todas as outras sessões (refresh tokens)."""
    if not verify_password(user.password_hash, current):
        raise InvalidCredentials
    user.password_hash = hash_password(new)
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await session.flush()
