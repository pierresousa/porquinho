"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { BudgetBar } from "@/components/insights/budget-bar";
import { MonthPicker } from "@/components/month-picker";
import { Card, PageHeader } from "@/components/ui";
import { addMonths, formatBRL, formatPercent, formatShortDate, monthRange } from "@/lib/format";
import { useMonthClose } from "@/lib/queries";
import type { CategoryChange } from "@/lib/types";

function Changes({ title, items, up }: { title: string; items: CategoryChange[]; up: boolean }) {
  return (
    <Card>
      <h2 className="text-base font-semibold">{title}</h2>
      {items.length === 0 ? (
        <p className="mt-2 text-sm text-zinc-500">Nada mudou mais de R$ 50 em relação à média.</p>
      ) : (
        <ul className="mt-3 space-y-2.5">
          {items.map((c) => (
            <li key={c.category?.id ?? "sem"} className="flex items-baseline justify-between gap-3 text-sm">
              <span className="min-w-0 truncate">
                {c.category?.icon ? `${c.category.icon} ` : ""}{c.category?.name ?? "Sem categoria"}
                <span className="block text-xs text-zinc-500">{formatBRL(c.amount)} · média {formatBRL(c.average)}</span>
              </span>
              <span className={`shrink-0 font-semibold tabular-nums ${up ? "text-rose-700" : "text-emerald-700"}`}>
                {up ? "+" : "−"}{formatBRL(Math.abs(Number(c.diff)))}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export default function MonthClosePage() {
  const [month, setMonth] = useState(() => addMonths(new Date(), -1));
  useEffect(() => {
    const wanted = new URLSearchParams(window.location.search).get("mes");
    if (wanted && /^\d{4}-\d{2}$/.test(wanted)) {
      const [y, m] = wanted.split("-").map(Number);
      setMonth(new Date(y, m - 1, 1));
    }
  }, []);
  const key = monthRange(month).from.slice(0, 7);
  const { data, isLoading } = useMonthClose(key);
  const expenseDiff = data?.previous_expense ? Number(data.expense) - Number(data.previous_expense) : null;

  return (
    <>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <PageHeader title="Fechamento do mês" subtitle="O resumo do que entrou, saiu e mudou." />
        <MonthPicker month={month} onChange={setMonth} />
      </div>

      {isLoading || !data ? (
        <div className="h-40 animate-pulse rounded-2xl bg-zinc-100" />
      ) : data.transactions === 0 ? (
        <Card>
          <p className="text-sm text-zinc-600">Nenhum lançamento neste mês.</p>
          <Link href="/importar" className="mt-2 inline-block text-sm font-medium text-brand-600">Importar extrato</Link>
        </Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="lg:col-span-2">
            <p className="text-lg font-semibold text-zinc-900">{data.headline}</p>
            <dl className="mt-4 grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
              <div>
                <dt className="text-zinc-500">Entrou</dt>
                <dd className="text-lg font-semibold tabular-nums">{formatBRL(data.income)}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">Saiu</dt>
                <dd className="text-lg font-semibold tabular-nums">{formatBRL(data.expense)}</dd>
                {expenseDiff !== null && (
                  <dd className={`text-xs ${expenseDiff > 0 ? "text-rose-700" : "text-emerald-700"}`}>
                    {expenseDiff > 0 ? "+" : "−"}{formatBRL(Math.abs(expenseDiff))} que o mês anterior
                  </dd>
                )}
              </div>
              <div>
                <dt className="text-zinc-500">Sobrou</dt>
                <dd className={`text-lg font-semibold tabular-nums ${Number(data.net) < 0 ? "text-rose-600" : ""}`}>
                  {formatBRL(data.net)}
                </dd>
              </div>
              <div>
                <dt className="text-zinc-500">Economia</dt>
                <dd className="text-lg font-semibold tabular-nums text-brand-700">{formatPercent(data.savings_rate)}</dd>
                {data.goal_pct && <dd className="text-xs text-zinc-500">meta {Number(data.goal_pct)}%</dd>}
              </div>
            </dl>
          </Card>

          <Changes title="O que mais subiu" items={data.increases} up />
          <Changes title="Onde você economizou" items={data.decreases} up={false} />

          <Card>
            <h2 className="text-base font-semibold">Maiores gastos</h2>
            <ul className="mt-3 space-y-2.5">
              {data.biggest.map((t) => (
                <li key={t.id} className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="min-w-0 truncate">
                    {t.description}
                    <span className="block text-xs text-zinc-500">
                      {formatShortDate(t.date)}{t.category ? ` · ${t.category.name}` : ""}
                    </span>
                  </span>
                  <span className="shrink-0 font-semibold tabular-nums">{formatBRL(t.amount)}</span>
                </li>
              ))}
            </ul>
          </Card>

          <Card>
            <h2 className="text-base font-semibold">Orçamentos</h2>
            {data.budgets_kept + data.budgets_over.length === 0 ? (
              <p className="mt-2 text-sm text-zinc-500">
                Sem limites definidos.{" "}
                <Link href="/planejamento?aba=orcamentos" className="font-medium text-brand-600">Criar orçamento</Link>
              </p>
            ) : (
              <>
                <p className="mt-1 text-sm text-zinc-600">
                  {data.budgets_kept} dentro do limite{data.budgets_over.length > 0 && `, ${data.budgets_over.length} estourado(s)`}.
                </p>
                <ul className="mt-3 space-y-4">
                  {data.budgets_over.map((b) => (
                    <li key={b.category?.id}><BudgetBar budget={b} /></li>
                  ))}
                </ul>
              </>
            )}
          </Card>
        </div>
      )}
    </>
  );
}
