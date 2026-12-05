import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, Numeric, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.modules.accounts.models import FinancialAccount
from app.modules.auth.models import User
from app.modules.categories.models import Category
from app.modules.envelopes.models import Envelope  # noqa: F401 (relationship)
from app.modules.imports.models import ImportBatch  # noqa: F401 (FK import_batches)
from app.shared.models import TimestampMixin, UUIDPkMixin

TRANSACTION_KINDS = ("income", "expense", "refund", "transfer", "card_payment", "fund", "investment")


class Transaction(UUIDPkMixin, TimestampMixin, Base):
    """Lançamento financeiro.

    ``amount`` tem sinal: negativo = saída de dinheiro, positivo = entrada.
    ``kind`` diz como o lançamento entra nos totais:

    - ``income``: ganho (soma na renda)
    - ``expense``: despesa (soma nos gastos)
    - ``refund``: estorno/reembolso (abate dos gastos)
    - ``investment``: aplicação, resgate ou rebalanceamento de carteira — também fora dos
      totais: o dinheiro continua seu, só muda de lugar.
    - ``transfer`` / ``card_payment``: movimentação entre contas próprias e
      pagamento de fatura — ficam FORA dos totais, senão o gasto do cartão
      seria contado duas vezes.
    """

    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_workspace_date", "workspace_id", "date"),
        # Uma transação ativa por hash; excluir/desfazer libera para reimportar.
        Index(
            "uq_transactions_workspace_dedup_hash",
            "workspace_id",
            "dedup_hash",
            unique=True,
            postgresql_where=text("dedup_hash IS NOT NULL AND deleted_at IS NULL"),
        ),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE")
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("financial_accounts.id"), index=True
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), index=True
    )

    date: Mapped[dt.date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    kind: Mapped[str] = mapped_column(String(20))
    # Para ``investment``: application (aplicação), redemption (resgate) ou rebalance (rebalanceamento).
    investment_action: Mapped[str | None] = mapped_column(String(12))
    description: Mapped[str] = mapped_column(String(500))
    notes: Mapped[str | None] = mapped_column(Text)
    installment_no: Mapped[int | None] = mapped_column(SmallInteger)
    installment_total: Mapped[int | None] = mapped_column(SmallInteger)
    # manual | none | import — a Fase 4 acrescenta rule_exact, rule_contains, similarity
    categorization_source: Mapped[str] = mapped_column(String(20), default="manual")
    # Importação: hash determinístico (conta, data, valor, ocorrência) e id do banco.
    dedup_hash: Mapped[str | None] = mapped_column(String(64))
    external_id: Mapped[str | None] = mapped_column(String(100))
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    # Lançamento dividido em categorias: as partes extras apontam para o original (que guarda a 1ª parte).
    split_parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), index=True
    )
    # Caixinha: no depósito/retirada (conta virtual "Caixinhas") e no gasto pago por ela (kind "fund").
    envelope_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("envelopes.id", ondelete="SET NULL"), index=True)
    # A pessoa escolheu à mão se o gasto sai (ou não) de uma caixinha: a regra por categoria não mexe mais.
    envelope_locked: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # Etiquetas livres ("Viagem Praia"), para somar o custo de um evento.
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list, server_default=text("'{}'"))

    account: Mapped[FinancialAccount] = relationship(lazy="raise")
    category: Mapped[Category | None] = relationship(lazy="raise")
    creator: Mapped[User | None] = relationship(lazy="raise")
    envelope: Mapped["Envelope | None"] = relationship(lazy="raise")
