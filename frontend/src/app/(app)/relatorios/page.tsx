"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

import { CategoryTable } from "@/components/reports/category-table";
import { ReportChart, type ReportPoint } from "@/components/reports/report-chart";
import { Card, PageHeader, Segmented } from "@/components/ui";
import { formatBRL, formatMonthShort, formatPercent, formatShortDate, todayISO, toISODate } from "@/lib/format";
import { useProjection, useReport, useTags } from "@/lib/queries";

type Mode = "year" | "period";

function shiftMonths(iso: string, delta: number): string {
  const [y, m] = iso.split("-").map(Number);
  return toISODate(new Date(y, m - 1 + delta, 1));
}

function delta(current: number, previous: number): string | null {
  if (!previous) return null;
  const pct = ((current - previous) / Math.abs(previous)) * 100;
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(0)}%`;
}

function Tile({ label, value, hint }: { label: string; value: string; hint?: string | null }) {
  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm">
      <p className="text-xs font-medium text-zinc-500">{label}</p>
      <p className="mt-1 text-lg font-semibold tracking-tight text-zinc-900">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-zinc-500">{hint}</p>}
    </div>
  );
}

function TagsCard() {
  const { data } = useTags();
  if (!data || data.length === 0) return null;
  return (
    <Card>
      <h2 className="text-base font-semibold">Etiquetas</h2>
      <p className="mt-0.5 text-sm text-zinc-500">Custo total de cada evento, somando todos os meses.</p>
      <ul className="mt-3 divide-y divide-zinc-100">
        {data.map((t) => (
          <li key={t.tag}>
            <Link href={`/transacoes?etiqueta=${encodeURIComponent(t.tag)}`}
              className="flex items-baseline justify-between gap-3 py-2 text-sm hover:bg-zinc-50">
              <span className="min-w-0">
                <span className="block truncate font-medium">#{t.tag}</span>
                <span className="block text-xs text-zinc-500">
                  {t.count} lançamento(s) · {formatShortDate(t.first_date)}
                  {t.first_date !== t.last_date && ` a ${formatShortDate(t.last_date)}`}
                </span>
              </span>
              <span className="shrink-0 font-semibold tabular-nums">{formatBRL(t.expense)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}

export default function ReportsPage() {
  const today = new Date();
  const [mode, setMode] = useState<Mode>("year");
  const [year, setYear] = useState(today.getFullYear());
  const [from, setFrom] = useState(shiftMonths(todayISO(), -5));
  const [to, setTo] = useState(todayISO());
  const [withProjection, setWithProjection] = useState(true);

  const params = mode === "year" ? { year } : { date_from: from, date_to: to };
  const report = useReport(params);
  const isCurrentYear = mode === "year" && year === today.getFullYear();
  const remainingMonths = 12 - (today.getMonth() + 1);
  const projection = useProjection(Math.max(remainingMonths, 3), null, isCurrentYear && withProjection && remainingMonths > 0);

  const data = report.data;
  const points: ReportPoint[] = useMemo(() => {
    if (!data) return [];
    const projected = new Map(
      (isCurrentYear && withProjection ? projection.data?.months ?? [] : []).map((m) => [m.month, m]),
    );
    const currentKey = todayISO().slice(0, 7);
    return data.months.map((m) => {
      const p = m.month > currentKey ? projected.get(m.month) : undefined;
      return p
        ? { month: m.month, income: Number(p.income), expense: Number(p.expense), projected: true }
        : { month: m.month, income: Number(m.income), expense: Number(m.expense), projected: false };
    });
  }, [data, projection.data, isCurrentYear, withProjection]);

  const forecastNet = points.some((p) => p.projected) ? points.reduce((s, p) => s + p.income - p.expense, 0) : null;
  const prevLabel = mode === "year" ? String(year - 1) : "período anterior";

  return (
    <>
      <PageHeader title="Relatórios" subtitle="Como foram seus ganhos e gastos ao longo do tempo." />

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="w-full sm:w-64">
          <Segmented
            label="Tipo de relatório"
            value={mode}
            onChange={setMode}
            options={[
              { value: "year", label: "Ano" },
              { value: "period", label: "Período" },
            ]}
          />
        </div>
        {mode === "year" ? (
          <div className="flex items-center gap-2 rounded-2xl border border-zinc-200 bg-white p-1.5 shadow-sm">
            <button type="button" aria-label="Ano anterior" onClick={() => setYear(year - 1)} className="rounded-xl px-3 py-1.5 text-lg text-zinc-500 hover:bg-zinc-100">
              ‹
            </button>
            <span className="w-14 text-center text-sm font-semibold">{year}</span>
            <button type="button" aria-label="Próximo ano" onClick={() => setYear(year + 1)} className="rounded-xl px-3 py-1.5 text-lg text-zinc-500 hover:bg-zinc-100">
              ›
            </button>
          </div>
        ) : (
          <div className="flex flex-wrap items-end gap-2">
            <label className="text-xs font-medium text-zinc-600">
              De
              <input type="date" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} className="mt-1 block rounded-xl border border-zinc-200 bg-white px-3 py-2 text-sm shadow-sm" />
            </label>
            <label className="text-xs font-medium text-zinc-600">
              Até
              <input type="date" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} className="mt-1 block rounded-xl border border-zinc-200 bg-white px-3 py-2 text-sm shadow-sm" />
            </label>
            {[3, 6, 12].map((n) => (
              <button
                key={n}
                type="button"
                onClick={() => {
                  setTo(todayISO());
                  setFrom(shiftMonths(todayISO(), -(n - 1)));
                }}
                className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs font-medium text-zinc-600 shadow-sm hover:border-brand-300"
              >
                {n} meses
              </button>
            ))}
          </div>
        )}
        {isCurrentYear && remainingMonths > 0 && (
          <label className="flex items-center gap-2 text-sm text-zinc-600">
            <input type="checkbox" checked={withProjection} onChange={(e) => setWithProjection(e.target.checked)} className="h-4 w-4 accent-brand-600" />
            Mostrar projeção até dezembro
          </label>
        )}
      </div>

      {report.isError && <p className="text-sm text-red-600">{report.error.message}</p>}
      {!data ? (
        <p className="py-10 text-center text-sm text-zinc-500">Carregando…</p>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Tile
              label="Ganhos"
              value={formatBRL(data.income)}
              hint={delta(Number(data.income), Number(data.previous.income)) && `${delta(Number(data.income), Number(data.previous.income))} vs ${prevLabel}`}
            />
            <Tile
              label="Despesas"
              value={formatBRL(data.expense)}
              hint={delta(Number(data.expense), Number(data.previous.expense)) && `${delta(Number(data.expense), Number(data.previous.expense))} vs ${prevLabel}`}
            />
            <Tile label="Sobra" value={formatBRL(data.net)} hint={`economia de ${formatPercent(data.savings_rate)}`} />
            <Tile
              label="Média por mês"
              value={formatBRL(data.monthly_expense_avg)}
              hint={`de gastos · ganhos ${formatBRL(data.monthly_income_avg)}`}
            />
          </div>

          {(data.best_month || forecastNet !== null) && (
            <Card className="text-sm text-zinc-700">
              <ul className="space-y-1">
                {data.best_month && (
                  <li>
                    Melhor mês: <strong>{formatMonthShort(data.best_month)}</strong>
                    {data.worst_month && data.worst_month !== data.best_month && (
                      <>
                        {" "}· mês mais apertado: <strong>{formatMonthShort(data.worst_month)}</strong>
                      </>
                    )}
                  </li>
                )}
                {forecastNet !== null && (
                  <li>
                    Fechamento previsto de {year} (realizado + projeção): sobra de <strong>{formatBRL(forecastNet)}</strong>
                  </li>
                )}
              </ul>
            </Card>
          )}

          <ReportChart points={points} />

          <div className="grid gap-4 lg:grid-cols-2">
            <CategoryTable
              title="Gastos por categoria"
              rows={data.expense_by_category}
              months={data.months.map((m) => m.month)}
              color="var(--chart-series-2)"
              emptyText="Nenhuma despesa no período."
            />
            <CategoryTable
              title="Ganhos por categoria"
              rows={data.income_by_category}
              months={data.months.map((m) => m.month)}
              color="var(--chart-series-1)"
              emptyText="Nenhum ganho no período."
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <h2 className="text-base font-semibold">Onde você mais gastou</h2>
              {data.top_merchants.length === 0 ? (
                <p className="py-6 text-center text-sm text-zinc-500">Nada por aqui.</p>
              ) : (
                <ol className="mt-3 divide-y divide-zinc-100">
                  {data.top_merchants.map((m, i) => (
                    <li key={m.name} className="flex items-center gap-3 py-2 text-sm">
                      <span className="w-5 text-xs text-zinc-400">{i + 1}</span>
                      <span className="min-w-0 flex-1 truncate">{m.name}</span>
                      <span className="text-xs text-zinc-500">{m.count}×</span>
                      <span className="font-medium">{formatBRL(m.total)}</span>
                    </li>
                  ))}
                </ol>
              )}
            </Card>
            <Card>
              <h2 className="text-base font-semibold">Maiores gastos</h2>
              {data.top_expenses.length === 0 ? (
                <p className="py-6 text-center text-sm text-zinc-500">Nada por aqui.</p>
              ) : (
                <ol className="mt-3 divide-y divide-zinc-100">
                  {data.top_expenses.map((t, i) => (
                    <li key={`${t.date}-${t.description}-${i}`} className="flex items-center gap-3 py-2 text-sm">
                      <span className="w-12 text-xs text-zinc-500">{formatShortDate(t.date)}</span>
                      <span className="min-w-0 flex-1 truncate">
                        {t.category?.icon ? `${t.category.icon} ` : ""}
                        {t.description}
                      </span>
                      <span className="font-medium">{formatBRL(t.amount)}</span>
                    </li>
                  ))}
                </ol>
              )}
            </Card>
          </div>
          <TagsCard />
          <p className="text-xs text-zinc-500">
            {data.transactions} lançamento(s) no período. Transferências entre contas e pagamentos de fatura não entram nos
            totais; estornos abatem as despesas.
          </p>
        </div>
      )}
    </>
  );
}
