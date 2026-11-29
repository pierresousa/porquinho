"use client";

import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card } from "@/components/ui";
import { formatBRL, formatCompactBRL, formatMonthShort } from "@/lib/format";
import { useWealth } from "@/lib/queries";

const TONE: Record<string, string> = {
  reserve: "bg-emerald-500",
  stocks: "bg-sky-500",
  crypto: "bg-amber-500",
  debts: "bg-rose-500",
};

export function WealthPanel() {
  const { data, isLoading } = useWealth();
  if (isLoading || !data) return <div className="h-48 animate-pulse rounded-2xl bg-zinc-100" />;
  const assets = Number(data.assets) || 1;
  const change = data.change !== null ? Number(data.change) : null;
  const points = data.history.map((h) => ({ label: formatMonthShort(h.month), total: Number(h.total) }));

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card className="lg:col-span-2">
        <p className="text-sm text-zinc-500">Patrimônio total</p>
        <p className="mt-1 text-4xl font-semibold tracking-tight tabular-nums text-zinc-900">{formatBRL(data.total)}</p>
        <p className="mt-1 text-sm text-zinc-600">
          {formatBRL(data.assets)} em investimentos − {formatBRL(data.debts)} de dívidas
          {change !== null && (
            <span className={change >= 0 ? "text-emerald-700" : "text-rose-700"}>
              {" "}· {change >= 0 ? "+" : "−"}{formatBRL(Math.abs(change))} desde o mês passado
            </span>
          )}
        </p>
      </Card>

      <Card>
        <h2 className="text-base font-semibold">Do que é feito</h2>
        <ul className="mt-4 space-y-4">
          {data.parts.map((p) => (
            <li key={p.key}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="min-w-0">
                  <span className="font-medium text-zinc-800">{p.label}</span>
                  {p.detail && <span className="block truncate text-xs text-zinc-500">{p.detail}</span>}
                </span>
                <span className={`shrink-0 font-semibold tabular-nums ${p.key === "debts" ? "text-rose-700" : ""}`}>
                  {p.key === "debts" && Number(p.value) > 0 ? "−" : ""}{formatBRL(p.value)}
                </span>
              </div>
              <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-zinc-100" aria-hidden="true">
                <div className={`h-full rounded-full ${TONE[p.key]}`}
                  style={{ width: `${Math.min(100, (Number(p.value) / assets) * 100)}%` }} />
              </div>
            </li>
          ))}
        </ul>
        <ul className="mt-4 space-y-1 text-xs text-zinc-500">
          {data.notes.map((n) => <li key={n}>{n}</li>)}
        </ul>
      </Card>

      <Card>
        <h2 className="text-base font-semibold">Evolução</h2>
        {points.length < 2 ? (
          <p className="mt-3 text-sm text-zinc-500">
            O Porquinho guarda uma foto do patrimônio por mês, sempre que você abre esta aba. A linha aparece a partir
            do segundo mês.
          </p>
        ) : (
          <div className="mt-3 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--color-zinc-100)" />
                <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={12} />
                <YAxis tickFormatter={(v) => formatCompactBRL(Number(v))} tickLine={false} axisLine={false} fontSize={12} width={64} />
                <Tooltip formatter={(v) => [formatBRL(Number(v)), "Patrimônio"]} />
                <Area type="monotone" dataKey="total" stroke="var(--chart-series-1)" strokeWidth={2}
                  fill="var(--chart-series-1)" fillOpacity={0.12} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>
    </div>
  );
}
