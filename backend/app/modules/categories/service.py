import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.categories.models import Category
from app.modules.categories.schemas import CategoryIn, CategoryUpdate
from app.shared.errors import Conflict, Forbidden, NotFound


def _visible(workspace_id: uuid.UUID):
    """Categorias do workspace + categorias padrão do sistema."""
    return or_(Category.workspace_id == workspace_id, Category.workspace_id.is_(None))


async def list_categories(
    session: AsyncSession, workspace_id: uuid.UUID, kind: str | None = None
) -> list[Category]:
    stmt = select(Category).where(_visible(workspace_id), Category.archived_at.is_(None))
    if kind:
        stmt = stmt.where(Category.kind == kind)
    stmt = stmt.order_by(Category.kind, Category.is_system.desc(), func.lower(Category.name))
    return list(await session.scalars(stmt))


async def get_visible_category(
    session: AsyncSession, workspace_id: uuid.UUID, category_id: uuid.UUID
) -> Category:
    category = await session.scalar(
        select(Category).where(Category.id == category_id, _visible(workspace_id))
    )
    if category is None:
        raise NotFound("Categoria não encontrada.")
    return category


async def _ensure_unique_name(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    kind: str,
    name: str,
    exclude_id: uuid.UUID | None = None,
) -> None:
    stmt = select(Category.id).where(
        _visible(workspace_id),
        Category.archived_at.is_(None),
        Category.kind == kind,
        func.lower(Category.name) == name.lower(),
    )
    if exclude_id is not None:
        stmt = stmt.where(Category.id != exclude_id)
    if await session.scalar(stmt) is not None:
        raise Conflict("Já existe uma categoria com esse nome.")


async def create_category(
    session: AsyncSession, workspace_id: uuid.UUID, data: CategoryIn
) -> Category:
    await _ensure_unique_name(session, workspace_id, data.kind, data.name)
    category = Category(
        workspace_id=workspace_id,
        kind=data.kind,
        name=data.name,
        icon=data.icon or None,
        color=data.color,
        is_system=False,
    )
    session.add(category)
    await session.flush()
    return category


def _ensure_editable(category: Category) -> None:
    if category.is_system or category.workspace_id is None:
        raise Forbidden("Categorias padrão não podem ser alteradas.")


async def update_category(
    session: AsyncSession, workspace_id: uuid.UUID, category: Category, data: CategoryUpdate
) -> Category:
    _ensure_editable(category)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("name"):
        await _ensure_unique_name(
            session, workspace_id, category.kind, changes["name"], exclude_id=category.id
        )
        category.name = changes["name"]
    if "icon" in changes:
        category.icon = changes["icon"] or None
    if "color" in changes:
        category.color = changes["color"]
    await session.flush()
    return category


async def archive_category(session: AsyncSession, category: Category) -> None:
    """Arquiva: some das listas, mas as transações antigas mantêm a categoria."""
    _ensure_editable(category)
    category.archived_at = datetime.now(UTC)
    await session.flush()
