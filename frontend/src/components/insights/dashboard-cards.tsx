"use client";

import Link from "next/link";

import { BudgetBar } from "@/components/insights/budget-bar";
import { Card } from "@/components/ui";
import { formatBRL } from "@/lib/format";
import { useAnomalies, useBudgets, useMonthClose, useMonthReview } from "@/lib/queries";

/** Orçamentos do mês atual, os mais apertados primeiro. */
export function BudgetsSummaryCard({ month }: { month: string }) {
  const { data } = useBudgets(month);
  if (!data) return null;
  if (data.budgets.length === 0) {
    return (
      <Card>
        <h2 className="text-base font-semibold">Orçamento do mês</h2>
        <p className="mt-2 text-sm text-zinc-500">
          Defina limites para as categorias em que quer gastar menos e acompanhe aqui.
        </p>
        <Link href="/planejamento?aba=orcamentos" className="mt-3 inline-block text-sm font-medium text-brand-600">
          Criar orçamento
        </Link>
      </Card>
    );
  }
  const shown = data.budgets.slice(0, 4);
  return (
    <Card>
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-base font-semibold">Orçamento do mês</h2>
        <Link href="/planejamento?aba=orcamentos" className="text-sm font-medium text-brand-600">Ver todos</Link>
      </div>
      <ul className="mt-4 space-y-4">
        {shown.map((b) => (
          <li key={b.category?.id}><BudgetBar budget={b} /></li>
        ))}
      </ul>
    </Card>
  );
}

/** Categorias que fugiram do padrão neste mês. */
export function AnomaliesCard() {
  const { data } = useAnomalies();
  if (!data || data.length === 0) return null;
  return (
    <Card className="border-amber-200 bg-amber-50/60 lg:col-span-2">
      <h2 className="text-base font-semibold text-amber-900">Fora do padrão este mês</h2>
      <ul className="mt-2 space-y-1.5 text-sm text-amber-900/90">
        {data.map((a) => (
          <li key={a.category?.id} className="flex gap-2">
            <span aria-hidden="true">{a.category?.icon ?? "•"}</span>
            <span>
              {a.text}{" "}
              <span className="text-amber-800/70">
                ({formatBRL(a.spent)} até agora; média {formatBRL(a.average)})
              </span>
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

/** Nos primeiros dias do mês: o resumo do mês que acabou. */
export function MonthCloseBanner({ month }: { month: string }) {
  const { data } = useMonthClose(month);
  if (!data || data.transactions === 0) return null;
  return (
    <Link
      href={`/fechamento?mes=${month}`}
      className="mb-4 flex flex-wrap items-center gap-3 rounded-2xl bg-brand-600 px-5 py-4 text-white shadow-sm hover:bg-brand-700"
    >
      <div className="min-w-0 flex-1">
        <p className="text-sm text-white/80">Fechamento do mês</p>
        <p className="font-semibold">{data.headline}</p>
      </div>
      <span className="shrink-0 rounded-full bg-white/15 px-3 py-1 text-sm font-medium">Ver resumo</span>
    </Link>
  );
}

/** Atalho para a revisão do mês quando há pendências. */
export function ReviewNudge({ month }: { month: string }) {
  const { data } = useMonthReview(month);
  if (!data) return null;
  const parts = [
    data.uncategorized_count > 0 && `${data.uncategorized_count} sem categoria`,
    data.duplicates.length > 0 && `${data.duplicates.length} possível(is) duplicata(s)`,
    data.bill_suggestions_count > 0 && `${data.bill_suggestions_count} conta(s) fixa(s) sugerida(s)`,
  ].filter(Boolean);
  if (parts.length === 0) return null; // extratos pendentes já aparecem nos lembretes
  return (
    <Link href="/revisao" className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-zinc-200 bg-white px-4 py-3 text-sm shadow-sm hover:bg-zinc-50">
      <span className="text-zinc-700">Revisão do mês: {parts.join(", ")}.</span>
      <span className="font-medium text-brand-600">Revisar</span>
    </Link>
  );
}
