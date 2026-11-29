import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import UUIDPkMixin


class EmergencyReserve(Base):
    """Configuração da reserva de emergência (uma por workspace)."""

    __tablename__ = "emergency_reserves"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    target_months: Mapped[int] = mapped_column(SmallInteger, default=6)
    # Se preenchido, substitui "meses × gasto mensal".
    target_amount_override: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ReserveMovement(UUIDPkMixin, Base):
    """Aporte (valor positivo) ou resgate (negativo) da reserva."""

    __tablename__ = "reserve_movements"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[dt.date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    # De quem é esta parte da reserva (num grupo, cada pessoa cuida da sua).
    holder_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    # opening (saldo inicial) | deposit (aporte) | withdraw (resgate) | yield (rendimento/ajuste de saldo)
    kind: Mapped[str] = mapped_column(String(10), default="deposit", server_default="deposit")
    # Lançamento do extrato que corresponde a este aporte/resgate (um por lançamento).
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL"), unique=True
    )
    # Em "opening"/"yield": o saldo total informado pela pessoa nessa data (uma "foto" do saldo).
    # Aportes/resgates com data até a foto já estão dentro dela e não somam de novo.
    snapshot_balance: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    transaction_original_kind: Mapped[str | None] = mapped_column(String(20))  # para desfazer o vínculo
    # Dinheiro da reserva separado para um objetivo (viagem, carro…): conta no objetivo e sai da
    # parte "livre" da reserva de emergência.
    goal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("savings_goals.id", ondelete="SET NULL"), index=True)
    note: Mapped[str | None] = mapped_column(String(200))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
