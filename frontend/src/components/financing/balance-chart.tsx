"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { formatBRL, formatCompactBRL } from "@/lib/format";
import type { ScheduleRow } from "@/lib/types";

type Point = { date: string; label: string; paid: number | null; projected: number | null };

function label(iso: string) {
  const [y, m] = iso.split("-");
  return `${m}/${y}`;
}

function BalanceTooltip({ active, payload }: { active?: boolean; payload?: { payload: Point }[] }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  const value = p.paid ?? p.projected;
  return (
    <div className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="font-semibold text-zinc-900">{p.label}</p>
      <p className="text-zinc-600">
        Saldo devedor: <span className="font-medium text-zinc-900">{value !== null ? formatBRL(value) : "—"}</span>
        {p.paid === null && " (projeção)"}
      </p>
    </div>
  );
}

/** Saldo devedor ao longo do tempo: linha cheia = até hoje; tracejada = projeção. Uma série, um tom. */
export function BalanceChart({ principal, history, projection }: { principal: string; history: ScheduleRow[]; projection: ScheduleRow[] }) {
  const points: Point[] = [];
  const past = history.filter((r) => r.balance_after !== null);
  if (past.length === 0 && projection.length > 0) {
    points.push({ date: projection[0].due_date, label: "Início", paid: Number(principal), projected: Number(principal) });
  }
  past.forEach((r, i) => {
    const v = Number(r.balance_after);
    points.push({ date: r.due_date, label: label(r.due_date), paid: v, projected: i === past.length - 1 ? v : null });
  });
  for (const r of projection) {
    if (r.balance_after === null) continue;
    points.push({ date: r.due_date, label: label(r.due_date), paid: null, projected: Number(r.balance_after) });
  }

  return (
    <div>
      <ul className="flex flex-wrap gap-4 text-xs text-zinc-600" aria-label="Legenda">
        <li className="flex items-center gap-1.5">
          <span className="h-0.5 w-4 bg-[var(--chart-series-1)]" aria-hidden="true" />
          Até hoje
        </li>
        <li className="flex items-center gap-1.5">
          <span className="w-4 border-t-2 border-dashed border-[var(--chart-series-1)]" aria-hidden="true" />
          Projeção
        </li>
      </ul>
      <div className="mt-2 h-56">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
            <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fill: "var(--chart-axis)", fontSize: 11 }} interval="preserveStartEnd" minTickGap={40} />
            <YAxis tickLine={false} axisLine={false} width={60} tick={{ fill: "var(--chart-axis)", fontSize: 11 }} tickFormatter={(v: number) => formatCompactBRL(v)} />
            <Tooltip content={<BalanceTooltip />} />
            <Line type="linear" dataKey="paid" stroke="var(--chart-series-1)" strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
            <Line type="linear" dataKey="projected" stroke="var(--chart-series-1)" strokeWidth={2} strokeDasharray="5 4" dot={false} connectNulls={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
