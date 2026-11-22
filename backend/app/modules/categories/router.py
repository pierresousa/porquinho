import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.categories import service
from app.modules.categories.schemas import CategoryIn, CategoryKind, CategoryOut, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
async def list_categories(
    ctx: CurrentWorkspace, session: DbSession, kind: CategoryKind | None = None
):
    return await service.list_categories(session, ctx.workspace.id, kind)


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
async def create_category(payload: CategoryIn, ctx: CurrentWorkspace, session: DbSession):
    category = await service.create_category(session, ctx.workspace.id, payload)
    await session.commit()
    return category


@router.patch("/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: uuid.UUID, payload: CategoryUpdate, ctx: CurrentWorkspace, session: DbSession
):
    category = await service.get_visible_category(session, ctx.workspace.id, category_id)
    await service.update_category(session, ctx.workspace.id, category, payload)
    await session.commit()
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_category(category_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession):
    category = await service.get_visible_category(session, ctx.workspace.id, category_id)
    await service.archive_category(session, category)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
