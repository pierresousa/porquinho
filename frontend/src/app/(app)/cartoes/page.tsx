"use client";

import Link from "next/link";
import { useState } from "react";

import { Button, Card, PageHeader } from "@/components/ui";
import { formatBRL, formatMonthShort, formatPercent, formatShortDate } from "@/lib/format";
import { INSTITUTION_LABEL } from "@/lib/labels";
import { useCards, useUpdateCardSettings } from "@/lib/queries";
import type { CardInvoice, CardOverview } from "@/lib/types";
import { HelpLink } from "@/components/help/help-link";

const STATUS: Record<CardInvoice["status"], { label: string; className: string }> = {
  paid: { label: "Paga", className: "bg-emerald-50 text-emerald-700" },
  open: { label: "A pagar", className: "bg-amber-50 text-amber-800" },
  overdue: { label: "Sem pagamento encontrado", className: "bg-rose-50 text-rose-700" },
};

function LimitBar({ card }: { card: CardOverview }) {
  if (!card.limit || Number(card.limit) <= 0) return null;
  const limit = Number(card.limit);
  const future = Math.min(Number(card.future_total), limit);
  const now = Math.min(Number(card.used) - Number(card.future_total), limit - future);
  const pct = (v: number) => `${Math.max(0, (v / limit) * 100)}%`;
  return (
    <div className="mt-4">
      <div className="flex h-2.5 gap-0.5 overflow-hidden rounded-full bg-zinc-100" role="img"
        aria-label={`Limite usado: ${formatBRL(card.used)} de ${formatBRL(card.limit)}`}>
        {now > 0 && <span className="rounded-full bg-brand-600" style={{ width: pct(now) }} />}
        {future > 0 && <span className="rounded-full bg-brand-300" style={{ width: pct(future) }} />}
      </div>
      <dl className="mt-2 grid grid-cols-3 gap-2 text-xs">
        <div>
          <dt className="flex items-center gap-1.5 text-zinc-500"><span className="h-2 w-2 rounded-full bg-brand-600" />Faturas a pagar</dt>
          <dd className="font-semibold tabular-nums">{formatBRL(Number(card.used) - Number(card.future_total))}</dd>
        </div>
        <div>
          <dt className="flex items-center gap-1.5 text-zinc-500"><span className="h-2 w-2 rounded-full bg-brand-300" />Parcelas futuras</dt>
          <dd className="font-semibold tabular-nums">{formatBRL(card.future_total)} · {formatPercent(card.future_share)}</dd>
        </div>
        <div>
          <dt className="text-zinc-500">Disponível</dt>
          <dd className={`font-semibold tabular-nums ${Number(card.available) < 0 ? "text-rose-600" : ""}`}>
            {formatBRL(card.available ?? 0)}
          </dd>
        </div>
      </dl>
    </div>
  );
}

function Settings({ card }: { card: CardOverview }) {
  const update = useUpdateCardSettings();
  const [open, setOpen] = useState(!card.limit && !card.due_day);
  const [limit, setLimit] = useState(card.limit ?? "");
  const [due, setDue] = useState(card.due_day ? String(card.due_day) : "");
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="text-xs font-medium text-brand-600">
        Limite {card.limit ? formatBRL(card.limit) : "não informado"} · vence dia {card.due_day ?? "?"} · alterar
      </button>
    );
  }
  return (
    <form
      className="mt-2 flex flex-wrap items-end gap-2 rounded-xl bg-zinc-50 p-3"
      onSubmit={async (e) => {
        e.preventDefault();
        await update.mutateAsync({
          id: card.account_id,
          ...(limit ? { card_limit: Number(String(limit).replace(",", ".")).toFixed(2) } : {}),
          ...(due ? { card_due_day: Number(due) } : {}),
        });
        setOpen(false);
      }}
    >
      <label className="text-xs text-zinc-600">
        Limite (R$)
        <input inputMode="decimal" value={limit} onChange={(e) => setLimit(e.target.value)}
          className="mt-1 block w-32 rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-sm" />
      </label>
      <label className="text-xs text-zinc-600">
        Dia do vencimento
        <input inputMode="numeric" value={due} onChange={(e) => setDue(e.target.value.replace(/\D/g, "").slice(0, 2))}
          className="mt-1 block w-20 rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-sm" />
      </label>
      <Button type="submit" loading={update.isPending} className="px-3 py-1.5">Salvar</Button>
    </form>
  );
}

function CardBlock({ card }: { card: CardOverview }) {
  const [current, ...older] = card.invoices;
  return (
    <Card>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-base font-semibold">{card.name}</h2>
        <span className="text-xs text-zinc-500">{INSTITUTION_LABEL[card.institution]}</span>
      </div>
      <Settings card={card} />
      <LimitBar card={card} />

      {card.invoices.length === 0 ? (
        <p className="mt-4 text-sm text-zinc-600">
          Nenhuma fatura importada.{" "}
          <Link href="/importar" className="font-medium text-brand-600">Importar fatura</Link>
        </p>
      ) : (
        <ul className="mt-4 divide-y divide-zinc-100">
          {[current, ...older].map((inv) => (
            <li key={inv.closing} className="flex items-start justify-between gap-3 py-2.5 text-sm">
              <span className="min-w-0">
                <span className="block font-medium">
                  Fatura de {formatMonthShort(inv.due.slice(0, 7))}
                </span>
                <span className="block text-xs text-zinc-500">
                  Fechou {formatShortDate(inv.closing)} · vence {formatShortDate(inv.due)}
                  {inv.due_estimated && " (estimado)"} · {inv.purchases} lançamentos
                  {Number(inv.installments) > 0 && ` · ${formatBRL(inv.installments)} em parcelas`}
                </span>
                {inv.paid_on && (
                  <span className="block text-xs text-zinc-500">Pagamento encontrado em {formatShortDate(inv.paid_on)}</span>
                )}
              </span>
              <span className="shrink-0 text-right">
                <span className="block font-semibold tabular-nums">{formatBRL(inv.total)}</span>
                <span className={`mt-0.5 inline-block rounded-full px-2 py-0.5 text-xs font-medium ${STATUS[inv.status].className}`}>
                  {STATUS[inv.status].label}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}

      {card.open_count > 0 && (
        <p className="mt-3 text-sm text-zinc-600">
          Depois do último fechamento: {formatBRL(card.open_total)} em {card.open_count} lançamento(s) ainda sem fatura.
        </p>
      )}

      {card.future.length > 0 && (
        <div className="mt-4">
          <h3 className="text-sm font-medium">Parcelas que ainda vão cair</h3>
          <ul className="mt-2 flex flex-wrap gap-2">
            {card.future.map((f) => (
              <li key={f.month} className="rounded-lg bg-zinc-50 px-2.5 py-1.5 text-xs">
                <span className="block text-zinc-500">{formatMonthShort(f.month)}</span>
                <span className="font-semibold tabular-nums">{formatBRL(f.amount)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}

export default function CardsPage() {
  const { data, isLoading } = useCards();
  return (
    <>
      <PageHeader title="Cartões" subtitle="Cada fatura com valor, vencimento e pagamento, e quanto do limite já está comprometido." />
      <div className="-mt-2 mb-4"><HelpLink topic="cartoes" /></div>
      {isLoading || !data ? (
        <div className="h-40 animate-pulse rounded-2xl bg-zinc-100" />
      ) : data.length === 0 ? (
        <Card>
          <p className="text-sm text-zinc-600">Nenhum cartão de crédito cadastrado.</p>
          <Link href="/configuracoes#contas" className="mt-2 inline-block text-sm font-medium text-brand-600">Adicionar cartão</Link>
        </Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {data.map((c) => <CardBlock key={c.account_id} card={c} />)}
        </div>
      )}
      <p className="mt-4 text-xs text-zinc-500">
        A fatura conta como paga quando há um &quot;Pagamento de fatura&quot; de valor parecido na conta corrente perto do
        vencimento (ou o pagamento aparece na fatura seguinte).
      </p>
    </>
  );
}
