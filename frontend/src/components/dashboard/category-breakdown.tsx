"use client";

import { Card } from "@/components/ui";
import { formatBRL, formatPercent } from "@/lib/format";
import type { Dashboard } from "@/lib/types";

const MAX_ROWS = 8;

/** Gastos por categoria: barras horizontais ordenadas (magnitude), um único tom. */
export function CategoryBreakdown({ data }: { data: Dashboard }) {
  const slices = data.by_category;
  const visible = slices.slice(0, MAX_ROWS);
  const rest = slices.slice(MAX_ROWS);
  if (rest.length > 0) {
    const amount = rest.reduce((s, r) => s + Number(r.amount), 0);
    const share = rest.reduce((s, r) => s + Number(r.share), 0);
    visible.push({
      category: { id: "outros", name: `Outras (${rest.length})`, icon: "…", color: null },
      amount: amount.toFixed(2),
      share: share.toFixed(4),
      count: rest.reduce((s, r) => s + r.count, 0),
    });
  }
  const max = Math.max(...visible.map((s) => Number(s.amount)), 1);

  return (
    <Card>
      <h2 className="text-base font-semibold">Gastos por categoria</h2>
      {visible.length === 0 ? (
        <p className="py-8 text-center text-sm text-zinc-500">Nenhuma despesa no período.</p>
      ) : (
        <ul className="mt-4 space-y-3">
          {visible.map((s) => {
            const name = s.category?.name ?? "Sem categoria";
            return (
              <li key={s.category?.id ?? "none"} title={`${name}: ${formatBRL(s.amount)} em ${s.count} lançamento(s)`}>
                <div className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="min-w-0 truncate text-zinc-800">
                    <span aria-hidden="true" className="mr-1.5">
                      {s.category?.icon ?? "·"}
                    </span>
                    {name}
                  </span>
                  <span className="shrink-0 text-zinc-900">
                    <span className="font-medium">{formatBRL(s.amount)}</span>
                    <span className="ml-2 text-xs text-zinc-500">{formatPercent(s.share)}</span>
                  </span>
                </div>
                <div className="mt-1 h-2 rounded-full bg-zinc-100">
                  <div
                    className="h-full rounded-full"
                    style={{
                      width: `${Math.max((Number(s.amount) / max) * 100, 1.5)}%`,
                      backgroundColor: "var(--chart-series-1)",
                    }}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
