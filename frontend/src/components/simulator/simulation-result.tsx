"use client";

import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Card } from "@/components/ui";
import { formatBRL, formatCompactBRL, formatMonthShort, formatPercent } from "@/lib/format";
import type { Simulation } from "@/lib/types";

const VERDICT = {
  comfortable: { icon: "✓", label: "Compra tranquila", color: "var(--status-good)" },
  tight: { icon: "!", label: "Compra apertada", color: "var(--status-warning)" },
  risky: { icon: "✕", label: "Compra arriscada", color: "var(--status-critical)" },
  no_income: { icon: "i", label: "Faltam dados", color: "var(--chart-axis)" },
} as const;

type Point = {
  label: string;
  value: number;
  goalLine: number | null;
  purchase: number;
  income: number;
  rate: string | null;
};

function ResultTooltip({
  active,
  payload,
  cash,
}: {
  active?: boolean;
  payload?: { payload: Point }[];
  cash: boolean;
}) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-zinc-900">{p.label}</p>
      <p className="text-zinc-600">
        {cash ? "Saldo projetado" : "Sobra do mês"}: <span className="font-medium text-zinc-900">{formatBRL(p.value)}</span>
      </p>
      {p.purchase > 0 && (
        <p className="text-zinc-600">
          Esta compra: <span className="font-medium text-zinc-900">{formatBRL(p.purchase)}</span>
        </p>
      )}
      {!cash && p.goalLine !== null && (
        <p className="text-zinc-600">
          Sobra p/ cumprir a meta: <span className="font-medium text-zinc-900">{formatBRL(p.goalLine)}</span>
        </p>
      )}
      <p className="text-zinc-600">
        Economia: <span className="font-medium text-zinc-900">{formatPercent(p.rate)}</span>
      </p>
    </div>
  );
}

export function SimulationResult({ result }: { result: Simulation }) {
  const cash = result.mode === "cash";
  const verdict = VERDICT[result.verdict];
  const goal = result.baseline.goal_pct !== null ? Number(result.baseline.goal_pct) / 100 : null;

  const points: Point[] = result.months.map((m) => ({
    label: formatMonthShort(m.month),
    value: cash ? Number(m.balance ?? 0) : Number(m.free),
    goalLine: goal !== null && Number(m.income) > 0 ? Number(m.income) * goal : null,
    purchase: Number(m.purchase),
    income: Number(m.income),
    rate: m.savings_rate,
  }));
  const showGoalLine = !cash && points.some((p) => p.goalLine !== null);

  const facts = [
    cash
      ? { label: "Saldo depois de pagar", value: formatBRL(result.balance_after_purchase ?? 0) }
      : { label: `${result.installments}x de`, value: formatBRL(result.installment_value) },
    { label: "Total pago", value: formatBRL(result.total_paid) },
    ...(Number(result.interest_paid) > 0 ? [{ label: "Juros", value: formatBRL(result.interest_paid) }] : []),
    { label: "Renda prometida/mês", value: formatBRL(result.baseline.promised_income_now) },
    {
      label: `Gasto típico/mês${result.baseline.months_used ? ` (${result.baseline.months_used} meses)` : ""}`,
      value: formatBRL(result.baseline.average_expense),
    },
    { label: "Parcelas já assumidas (próx. mês)", value: formatBRL(result.baseline.committed_next_month) },
  ];

  return (
    <div className="space-y-4">
      <Card>
        <p className="flex items-center gap-2 text-base font-semibold">
          <span
            aria-hidden="true"
            className="flex h-6 w-6 items-center justify-center rounded-full text-sm text-white"
            style={{ backgroundColor: verdict.color }}
          >
            {verdict.icon}
          </span>
          {verdict.label}
        </p>
        <p className="mt-2 text-sm text-zinc-600">{result.verdict_text}</p>
        <dl className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3">
          {facts.map((f) => (
            <div key={f.label} className="rounded-xl bg-zinc-50 p-3">
              <dt className="text-[11px] text-zinc-500">{f.label}</dt>
              <dd className="text-sm font-semibold text-zinc-900">{f.value}</dd>
            </div>
          ))}
        </dl>
        {result.baseline.months_used === 0 && (
          <p className="mt-3 text-xs text-zinc-500">
            Ainda não há meses completos com lançamentos — o gasto típico ficou zerado. Importe extratos antigos para
            uma projeção realista.
          </p>
        )}
      </Card>

      <Card>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-base font-semibold">{cash ? "Saldo projetado" : "Sobra de cada mês"}</h2>
          {showGoalLine && (
            <ul className="flex gap-3 text-xs text-zinc-600" aria-label="Legenda">
              <li className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: "var(--chart-series-1)" }} aria-hidden="true" />
                Sobra
              </li>
              <li className="flex items-center gap-1.5">
                <span className="w-4 border-t-2 border-dashed" style={{ borderColor: "var(--chart-neutral)" }} aria-hidden="true" />
                Mínimo p/ a meta
              </li>
            </ul>
          )}
        </div>
        <div className="mt-4 h-64">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={points} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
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
              <ReferenceLine y={0} stroke="var(--chart-axis)" />
              <Tooltip content={<ResultTooltip cash={cash} />} cursor={{ fill: "rgba(120,113,108,0.08)" }} />
              {cash ? (
                <Line type="monotone" dataKey="value" stroke="var(--chart-series-1)" strokeWidth={2} dot={false} activeDot={{ r: 4 }} />
              ) : (
                <Bar dataKey="value" fill="var(--chart-series-1)" radius={[4, 4, 0, 0]} maxBarSize={22} />
              )}
              {showGoalLine && (
                <Line
                  type="stepAfter"
                  dataKey="goalLine"
                  stroke="var(--chart-neutral)"
                  strokeWidth={2}
                  strokeDasharray="5 4"
                  dot={false}
                  activeDot={false}
                  isAnimationActive={false}
                />
              )}
            </ComposedChart>
          </ResponsiveContainer>
        </div>

        <details className="mt-3 text-sm" open>
          <summary className="cursor-pointer text-xs font-medium text-zinc-500">Mês a mês</summary>
          <div className="relative mt-2 overflow-x-auto">
            <table className="w-full min-w-[520px] text-xs">
              <thead className="text-left text-zinc-500">
                <tr>
                  <th className="py-1 pr-2 font-medium">Mês</th>
                  <th className="py-1 pr-2 text-right font-medium">Renda</th>
                  <th className="py-1 pr-2 text-right font-medium">Gastos</th>
                  <th className="py-1 pr-2 text-right font-medium">Parcelas</th>
                  <th className="py-1 pr-2 text-right font-medium">Esta compra</th>
                  <th className="py-1 pr-2 text-right font-medium">{cash ? "Saldo" : "Sobra"}</th>
                  <th className="py-1 text-right font-medium">Meta</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {result.months.map((m) => (
                  <tr key={m.month}>
                    <td className="py-1 pr-2">{formatMonthShort(m.month)}</td>
                    <td className="py-1 pr-2 text-right">{formatBRL(m.income)}</td>
                    <td className="py-1 pr-2 text-right">{formatBRL(m.baseline_expense)}</td>
                    <td className="py-1 pr-2 text-right">{formatBRL(m.committed)}</td>
                    <td className="py-1 pr-2 text-right">{Number(m.purchase) ? formatBRL(m.purchase) : "—"}</td>
                    <td className={`py-1 pr-2 text-right font-medium ${Number(cash ? m.balance : m.free) < 0 ? "text-rose-600" : ""}`}>
                      {formatBRL(cash ? (m.balance ?? 0) : m.free)}
                    </td>
                    <td className="py-1 text-right">
                      {m.meets_goal === null ? "—" : m.meets_goal ? "✓ cumpre" : "✕ não cumpre"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </Card>
    </div>
  );
}
