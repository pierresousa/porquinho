"use client";

import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card } from "@/components/ui";
import { formatBRL, formatCompactBRL, formatMonthShort, formatPercent } from "@/lib/format";

export interface ReportPoint {
  month: string;
  income: number;
  expense: number;
  projected: boolean;
}

const SERIES = [
  { key: "income", name: "Ganhos", color: "var(--chart-series-1)" },
  { key: "expense", name: "Despesas", color: "var(--chart-series-2)" },
] as const;

type Row = ReportPoint & { label: string; net: number };

function MonthTooltip({ active, payload }: { active?: boolean; payload?: { payload: Row }[] }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-zinc-900">
        {p.label}
        {p.projected && <span className="ml-1.5 font-normal text-zinc-500">(projeção)</span>}
      </p>
      {SERIES.map((s) => (
        <p key={s.key} className="flex items-center gap-2 text-zinc-600">
          <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: s.color }} aria-hidden="true" />
          {s.name}: <span className="font-medium text-zinc-900">{formatBRL(p[s.key])}</span>
        </p>
      ))}
      <p className="mt-1 border-t border-zinc-100 pt-1 text-zinc-600">
        Sobra: <span className="font-medium text-zinc-900">{formatBRL(p.net)}</span>
        {p.income > 0 && <> · economia {formatPercent(p.net / p.income)}</>}
      </p>
    </div>
  );
}

export function ReportChart({ points, title = "Mês a mês" }: { points: ReportPoint[]; title?: string }) {
  const rows: Row[] = points.map((p) => ({ ...p, label: formatMonthShort(p.month), net: p.income - p.expense }));
  const hasProjection = rows.some((r) => r.projected);
  const empty = rows.every((r) => r.income === 0 && r.expense === 0);

  return (
    <Card>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-base font-semibold">{title}</h2>
        <ul className="flex flex-wrap gap-3 text-xs text-zinc-600" aria-label="Legenda">
          {SERIES.map((s) => (
            <li key={s.key} className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: s.color }} aria-hidden="true" />
              {s.name}
            </li>
          ))}
          {hasProjection && (
            <li className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-zinc-400 opacity-40" aria-hidden="true" />
              Tom claro = projeção
            </li>
          )}
        </ul>
      </div>

      {empty ? (
        <p className="py-10 text-center text-sm text-zinc-500">Sem lançamentos neste período.</p>
      ) : (
        <div className="mt-4 h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={rows} barGap={2} barCategoryGap="24%" margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
              <XAxis
                dataKey="label"
                tickLine={false}
                axisLine={false}
                tick={{ fill: "var(--chart-axis)", fontSize: 11 }}
                interval="preserveStartEnd"
                minTickGap={8}
              />
              <YAxis
                tickLine={false}
                axisLine={false}
                width={56}
                tick={{ fill: "var(--chart-axis)", fontSize: 11 }}
                tickFormatter={(v: number) => formatCompactBRL(v)}
              />
              <Tooltip content={<MonthTooltip />} cursor={{ fill: "rgba(120,113,108,0.08)" }} />
              {SERIES.map((s) => (
                <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} radius={[4, 4, 0, 0]} maxBarSize={18}>
                  {rows.map((r) => (
                    <Cell key={r.month} fillOpacity={r.projected ? 0.4 : 1} />
                  ))}
                </Bar>
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-xs font-medium text-zinc-500">Ver em tabela</summary>
        <div className="relative mt-2 overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="text-left text-zinc-500">
              <tr>
                <th className="py-1 pr-3 font-medium">Mês</th>
                <th className="py-1 pr-3 text-right font-medium">Ganhos</th>
                <th className="py-1 pr-3 text-right font-medium">Despesas</th>
                <th className="py-1 pr-3 text-right font-medium">Sobra</th>
                <th className="py-1 text-right font-medium">Economia</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100">
              {rows.map((r) => (
                <tr key={r.month} className={r.projected ? "text-zinc-500" : ""}>
                  <td className="py-1 pr-3">
                    {r.label}
                    {r.projected && " (proj.)"}
                  </td>
                  <td className="py-1 pr-3 text-right">{formatBRL(r.income)}</td>
                  <td className="py-1 pr-3 text-right">{formatBRL(r.expense)}</td>
                  <td className="py-1 pr-3 text-right">{formatBRL(r.net)}</td>
                  <td className="py-1 text-right">{r.income > 0 ? formatPercent(r.net / r.income) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </Card>
  );
}
