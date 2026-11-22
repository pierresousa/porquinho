"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card } from "@/components/ui";
import { formatBRL, formatCompactBRL, formatShortDate, todayISO } from "@/lib/format";
import type { Dashboard } from "@/lib/types";

type Point = { date: string; spent: number | null; ideal: number | null };

function PaceTooltip({ active, payload }: { active?: boolean; payload?: { payload: Point }[] }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-zinc-900">{formatShortDate(p.date)}</p>
      {p.spent !== null && (
        <p className="text-zinc-600">
          Gasto acumulado: <span className="font-medium text-zinc-900">{formatBRL(p.spent)}</span>
        </p>
      )}
      {p.ideal !== null && (
        <p className="text-zinc-600">
          Ritmo da meta: <span className="font-medium text-zinc-900">{formatBRL(p.ideal)}</span>
        </p>
      )}
    </div>
  );
}

/** Gasto acumulado no mês × ritmo que mantém a meta (linha tracejada). */
export function PaceChart({ data }: { data: Dashboard }) {
  if (data.daily.length === 0) return null;
  const today = todayISO();
  const limit = data.goal.spending_limit !== null ? Number(data.goal.spending_limit) : null;
  const days = data.daily.length;
  const points: Point[] = data.daily.map((d, i) => ({
    date: d.date,
    spent: d.date <= today ? Number(d.cumulative) : null, // não desenha o futuro
    ideal: limit !== null ? (limit * (i + 1)) / days : null,
  }));
  const hasReference = limit !== null;

  return (
    <Card>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-base font-semibold">Ritmo de gastos no mês</h2>
        {hasReference && (
          <ul className="flex gap-3 text-xs text-zinc-600" aria-label="Legenda">
            <li className="flex items-center gap-1.5">
              <span className="h-0.5 w-4 rounded" style={{ backgroundColor: "var(--chart-series-2)" }} aria-hidden="true" />
              Gasto acumulado
            </li>
            <li className="flex items-center gap-1.5">
              <span className="w-4 border-t-2 border-dashed" style={{ borderColor: "var(--chart-neutral)" }} aria-hidden="true" />
              Ritmo da meta
            </li>
          </ul>
        )}
      </div>
      <div className="mt-4 h-56">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
            <XAxis
              dataKey="date"
              tickLine={false}
              axisLine={false}
              tick={{ fill: "var(--chart-axis)", fontSize: 11 }}
              tickFormatter={(d: string) => String(Number(d.slice(8)))}
              interval="preserveStartEnd"
              minTickGap={16}
            />
            <YAxis
              tickLine={false}
              axisLine={false}
              width={56}
              tick={{ fill: "var(--chart-axis)", fontSize: 11 }}
              tickFormatter={(v: number) => formatCompactBRL(v)}
            />
            <Tooltip content={<PaceTooltip />} cursor={{ stroke: "var(--chart-axis)", strokeDasharray: "3 3" }} />
            {hasReference && (
              <Line
                type="linear"
                dataKey="ideal"
                stroke="var(--chart-neutral)"
                strokeWidth={2}
                strokeDasharray="5 4"
                dot={false}
                activeDot={false}
                isAnimationActive={false}
              />
            )}
            <Line
              type="monotone"
              dataKey="spent"
              stroke="var(--chart-series-2)"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, strokeWidth: 2, stroke: "#fff" }}
              connectNulls={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      {!hasReference && (
        <p className="mt-2 text-xs text-zinc-500">Defina uma meta de economia para ver o ritmo ideal.</p>
      )}
    </Card>
  );
}
