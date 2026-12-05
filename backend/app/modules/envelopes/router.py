import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.envelopes import service
from app.modules.envelopes.schemas import EnvelopeIn, EnvelopesOut, EnvelopeUpdate, MoveIn, TxEnvelopeIn
from app.modules.transactions import service as transactions
from app.modules.transactions.schemas import TransactionOut

router = APIRouter(tags=["envelopes"])


@router.get("/envelopes", response_model=EnvelopesOut, summary="Caixinhas, saldos e o que falta guardar no mês")
async def overview(ctx: CurrentWorkspace, session: DbSession) -> EnvelopesOut:
    return await service.overview(session, ctx.workspace.id)


@router.post("/envelopes", response_model=EnvelopesOut, status_code=status.HTTP_201_CREATED, summary="Criar caixinha")
async def create(payload: EnvelopeIn, ctx: CurrentWorkspace, session: DbSession) -> EnvelopesOut:
    await service.create(session, ctx, payload)
    await session.commit()
    return await service.overview(session, ctx.workspace.id)


@router.patch("/envelopes/{envelope_id}", response_model=EnvelopesOut, summary="Editar caixinha")
async def update(envelope_id: uuid.UUID, payload: EnvelopeUpdate, ctx: CurrentWorkspace,
                 session: DbSession) -> EnvelopesOut:
    await service.update(session, ctx, envelope_id, payload)
    await session.commit()
    return await service.overview(session, ctx.workspace.id)


@router.delete("/envelopes/{envelope_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Encerrar caixinha (saldo positivo volta para o mês)")
async def archive(envelope_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession,
                  purge: bool = False) -> Response:
    """``purge=true``: excluir de vez (apaga o que foi guardado/retirado; gastos voltam ao normal)."""
    if purge:
        await service.purge(session, ctx, envelope_id)
    else:
        await service.archive(session, ctx, envelope_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/envelopes/{envelope_id}/deposit", response_model=EnvelopesOut, status_code=status.HTTP_201_CREATED,
             summary="Guardar na caixinha (conta como despesa do mês)")
async def deposit(envelope_id: uuid.UUID, payload: MoveIn, ctx: CurrentWorkspace, session: DbSession) -> EnvelopesOut:
    await service.move(session, ctx, envelope_id, payload)
    await session.commit()
    return await service.overview(session, ctx.workspace.id)


@router.post("/envelopes/{envelope_id}/withdraw", response_model=EnvelopesOut, status_code=status.HTTP_201_CREATED,
             summary="Retirar da caixinha sem gastar (volta para o mês)")
async def withdraw(envelope_id: uuid.UUID, payload: MoveIn, ctx: CurrentWorkspace, session: DbSession) -> EnvelopesOut:
    await service.move(session, ctx, envelope_id, payload, withdraw=True)
    await session.commit()
    return await service.overview(session, ctx.workspace.id)


@router.put("/transactions/{transaction_id}/envelope", response_model=TransactionOut,
            summary="Escolher à mão se um gasto sai de uma caixinha (ou voltar para a regra automática)")
async def set_transaction(transaction_id: uuid.UUID, payload: TxEnvelopeIn, ctx: CurrentWorkspace,
                          session: DbSession) -> TransactionOut:
    tx = await transactions.get_transaction(session, ctx.workspace.id, transaction_id)
    await service.set_transaction(session, ctx.workspace.id, tx, payload.envelope_id, payload.auto)
    await session.commit()
    return transactions.to_out(await transactions.get_transaction(session, ctx.workspace.id, transaction_id))


@router.patch("/envelopes/{envelope_id}/moves/{transaction_id}", response_model=EnvelopesOut,
              summary="Corrigir um \"guardei\" ou \"retirei\" (valor, data, observação)")
async def update_move(envelope_id: uuid.UUID, transaction_id: uuid.UUID, payload: MoveIn, ctx: CurrentWorkspace,
                      session: DbSession) -> EnvelopesOut:
    await service.update_move(session, ctx, envelope_id, transaction_id, payload)
    await session.commit()
    return await service.overview(session, ctx.workspace.id)


@router.delete("/envelopes/{envelope_id}/moves/{transaction_id}", response_model=EnvelopesOut,
               summary="Apagar um \"guardei\" ou \"retirei\"")
async def delete_move(envelope_id: uuid.UUID, transaction_id: uuid.UUID, ctx: CurrentWorkspace,
                      session: DbSession) -> EnvelopesOut:
    await service.delete_move(session, ctx, envelope_id, transaction_id)
    await session.commit()
    return await service.overview(session, ctx.workspace.id)
