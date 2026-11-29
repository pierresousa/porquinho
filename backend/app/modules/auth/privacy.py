"""Direitos do titular (LGPD, art. 18): acesso, correção, sessões, aceite dos termos e exclusão."""

import datetime as dt
import uuid

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.legal import TERMS_VERSION
from app.core.security import hash_token, verify_password
from app.modules.auth.models import PasswordResetToken, RefreshToken, User
from app.modules.splits.models import SplitGroup, SplitParticipant
from app.modules.workspaces.models import MemberRole, Workspace, WorkspaceMember, WorkspaceType
from app.shared.errors import Forbidden, InvalidInput, NotFound

REMOVED = "Conta excluída"
PURGE_AFTER = dt.timedelta(days=30)


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


async def accept_terms(session: AsyncSession, user: User) -> None:
    user.terms_version, user.terms_accepted_at = TERMS_VERSION, _now()
    await session.flush()


async def purge_expired(session: AsyncSession) -> None:
    """Minimização: apaga sessões e links de senha vencidos há mais de 30 dias."""
    limit = _now() - PURGE_AFTER
    await session.execute(
        delete(RefreshToken).where(or_(RefreshToken.expires_at < limit, RefreshToken.revoked_at < limit))
    )
    await session.execute(
        delete(PasswordResetToken).where(or_(PasswordResetToken.expires_at < limit, PasswordResetToken.used_at < limit))
    )


# ------------------------------------------------------------------ sessões


async def list_sessions(session: AsyncSession, user: User, current_raw: str | None) -> list[dict]:
    """Um item por login (família de tokens rotacionados), só os ativos."""
    now = _now()
    tokens = await session.scalars(
        select(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None), RefreshToken.expires_at > now)
        .order_by(RefreshToken.created_at)
    )
    current_family = None
    if current_raw:
        current_family = await session.scalar(
            select(RefreshToken.family_id).where(RefreshToken.token_hash == hash_token(current_raw))
        )
    families: dict[uuid.UUID, dict] = {}
    for t in tokens:
        item = families.setdefault(t.family_id, {"id": t.family_id, "started_at": t.created_at})
        item.update(last_used_at=t.created_at, user_agent=t.user_agent, expires_at=t.expires_at,
                    current=t.family_id == current_family)
    return sorted(families.values(), key=lambda s: s["last_used_at"], reverse=True)


async def revoke_session(session: AsyncSession, user: User, family_id: uuid.UUID) -> None:
    result = await session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )
    if not result.rowcount:
        raise NotFound("Sessão não encontrada.")


# ------------------------------------------------------------ acesso (export)


async def export_account(session: AsyncSession, user: User) -> dict:
    memberships = await session.execute(
        select(Workspace, WorkspaceMember)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user.id)
        .order_by(WorkspaceMember.joined_at)
    )
    sessions = await session.scalars(
        select(RefreshToken).where(RefreshToken.user_id == user.id).order_by(RefreshToken.created_at)
    )
    splits = await session.execute(
        select(SplitGroup, SplitParticipant)
        .join(SplitParticipant, SplitParticipant.split_group_id == SplitGroup.id)
        .where(SplitParticipant.user_id == user.id)
    )
    iso = lambda d: d.isoformat() if d else None  # noqa: E731
    return {
        "gerado_em": iso(_now()),
        "observacao": (
            "Dados da sua conta. Os dados financeiros de cada espaço (lançamentos, contas, investimentos) "
            "estão no backup do espaço, em Configurações → Seus dados."
        ),
        "conta": {
            "nome": user.name,
            "email": user.email,
            "criada_em": iso(user.created_at),
            "tem_senha": user.has_password,
            "login_com_google": user.google_sub is not None,
            "termos_versao_aceita": user.terms_version,
            "termos_aceitos_em": iso(user.terms_accepted_at),
            "lembretes_por_email": user.notify_email,
        },
        "espacos": [
            {"nome": w.name, "tipo": str(w.type), "papel": str(m.role), "entrou_em": iso(m.joined_at)}
            for w, m in memberships
        ],
        "sessoes": [
            {"inicio": iso(t.created_at), "navegador": t.user_agent, "expira_em": iso(t.expires_at),
             "encerrada_em": iso(t.revoked_at)}
            for t in sessions
        ],
        "divisoes": [
            {"divisao": g.name, "como": p.display_name, "pessoas": [m.get("name") for m in (p.members or [])]}
            for g, p in splits
        ],
    }


# ------------------------------------------------------------------ correção


async def update_profile(session: AsyncSession, user: User, name: str | None, notify_email: bool | None) -> None:
    if notify_email is not None:
        user.notify_email = notify_email
    if name:
        user.name = name
        await session.execute(
            update(SplitParticipant)
            .where(SplitParticipant.user_id == user.id, SplitParticipant.household_workspace_id.is_(None))
            .values(display_name=name)
        )
    await session.flush()


# ------------------------------------------------------------------ exclusão


async def _personal_workspace(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID | None:
    return await session.scalar(
        select(Workspace.id).where(Workspace.owner_id == user_id, Workspace.type == WorkspaceType.personal)
    )


async def delete_account(session: AsyncSession, user: User, password: str | None, confirm_email: str | None) -> None:
    """Apaga a conta e tudo o que é só dela.

    - Espaço pessoal e grupos em que só ela participa: apagados com todos os dados.
    - Grupos com outras pessoas: continuam; se ela era a dona, a posse passa para outro membro.
    - Divisões de despesas: o nome dela vira "Conta excluída" para os demais; divisões criadas
      por ela que têm outros participantes passam para um deles em vez de sumir.
    """
    if user.has_password:
        if not password or not verify_password(user.password_hash, password):
            raise Forbidden("Senha incorreta.")
    elif (confirm_email or "").strip().lower() != user.email:
        raise InvalidInput("Digite o seu e-mail para confirmar.")

    # Grupos: transfere a posse ou apaga quando ninguém mais participa.
    rows = await session.execute(
        select(Workspace)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user.id)
    )
    doomed: set[uuid.UUID] = set()
    mine: set[uuid.UUID] = set()
    for (workspace,) in rows:
        mine.add(workspace.id)
        others = list(
            await session.scalars(
                select(WorkspaceMember)
                .where(WorkspaceMember.workspace_id == workspace.id, WorkspaceMember.user_id != user.id)
                .order_by(WorkspaceMember.joined_at)
            )
        )
        if workspace.type == WorkspaceType.personal or not others:
            doomed.add(workspace.id)
        elif workspace.owner_id == user.id:
            heir = next((m for m in others if m.role == MemberRole.admin), others[0])
            heir.role = MemberRole.owner
            workspace.owner_id = heir.user_id

    # Divisões criadas em espaços que vão sumir: passam para outro participante com conta.
    for group in await session.scalars(select(SplitGroup).where(SplitGroup.workspace_id.in_(doomed))):
        heirs = await session.scalars(
            select(SplitParticipant.user_id)
            .where(SplitParticipant.split_group_id == group.id, SplitParticipant.user_id.is_not(None),
                   SplitParticipant.user_id != user.id)
            .order_by(SplitParticipant.joined_at)
        )
        for heir in heirs:
            target = await _personal_workspace(session, heir)
            if target:
                group.workspace_id, group.created_by = target, heir
                break

    # Nome dela some das divisões que continuam.
    uid = str(user.id)
    involved = await session.scalars(
        select(SplitParticipant).where(
            or_(SplitParticipant.user_id == user.id, SplitParticipant.household_workspace_id.in_(mine))
        )
    )
    for part in involved:
        members = part.members or []
        touched = any(m.get("user_id") == uid for m in members)
        if part.user_id == user.id:
            part.display_name, touched = REMOVED, True
        if touched:
            part.members = [
                {"user_id": None, "name": REMOVED} if m.get("user_id") == uid else m for m in members
            ]

    await session.flush()
    for workspace_id in doomed:
        await session.execute(delete(Workspace).where(Workspace.id == workspace_id))
    await session.delete(user)
    await session.flush()
