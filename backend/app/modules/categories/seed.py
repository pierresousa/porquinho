"""Categorias padrão do sistema (visíveis em todos os workspaces).

IDs determinísticos (uuid5) => a sincronização é idempotente e renomear aqui
atualiza o banco no próximo start sem duplicar nada. NUNCA mude um ``slug``
existente: ele é a identidade da categoria.
"""

import uuid

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.categories.models import Category

_NAMESPACE = uuid.UUID("6f1c5a52-6a49-4c0e-9a59-6b1f3b0c7a10")

# (kind, slug, nome, ícone, cor)
SYSTEM_CATEGORIES: list[tuple[str, str, str, str, str]] = [
    ("income", "salario", "Salário", "💼", "#16a34a"),
    ("income", "plr", "PLR", "🎯", "#15803d"),
    ("income", "hora-extra", "Hora Extra", "⏱️", "#22c55e"),
    ("income", "atividade-extra", "Atividade Extra", "🚗", "#65a30d"),
    ("income", "rendimentos", "Rendimentos", "📈", "#0d9488"),
    ("income", "outros-ganhos", "Outros ganhos", "➕", "#4d7c0f"),
    ("expense", "mercado", "Mercado", "🛒", "#ea580c"),
    ("expense", "restaurantes", "Restaurantes e delivery", "🍔", "#f97316"),
    ("expense", "transporte", "Transporte", "🚌", "#2563eb"),
    ("expense", "moradia", "Moradia", "🏠", "#7c3aed"),
    ("expense", "contas-casa", "Contas da casa", "💡", "#8b5cf6"),
    ("expense", "saude", "Saúde", "🩺", "#dc2626"),
    ("expense", "educacao", "Educação", "📚", "#0891b2"),
    ("expense", "lazer", "Lazer", "🎬", "#db2777"),
    ("expense", "assinaturas", "Assinaturas", "📺", "#c026d3"),
    ("expense", "compras", "Compras", "🛍️", "#e11d48"),
    ("expense", "vestuario", "Vestuário", "👕", "#be185d"),
    ("expense", "viagem", "Viagem", "✈️", "#0284c7"),
    ("expense", "pets", "Pets", "🐾", "#a16207"),
    ("expense", "cuidados-pessoais", "Cuidados pessoais", "💇", "#d946ef"),
    ("expense", "presentes-doacoes", "Presentes e doações", "🎁", "#f43f5e"),
    ("expense", "impostos-taxas", "Impostos e taxas", "🧾", "#475569"),
    ("expense", "outros-gastos", "Outros gastos", "📦", "#64748b"),
]


def system_category_id(kind: str, slug: str) -> uuid.UUID:
    return uuid.uuid5(_NAMESPACE, f"{kind}:{slug}")


async def ensure_system_categories(session: AsyncSession) -> None:
    rows = [
        {
            "id": system_category_id(kind, slug),
            "workspace_id": None,
            "kind": kind,
            "name": name,
            "icon": icon,
            "color": color,
            "is_system": True,
        }
        for kind, slug, name, icon, color in SYSTEM_CATEGORIES
    ]
    stmt = pg_insert(Category).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Category.id],
        set_={
            "kind": stmt.excluded.kind,
            "name": stmt.excluded.name,
            "icon": stmt.excluded.icon,
            "color": stmt.excluded.color,
        },
    )
    await session.execute(stmt)
