"use client";

import { Card } from "@/components/ui";
import { formatBRL, formatPercent } from "@/lib/format";
import { useMemberSpending } from "@/lib/queries";

/** Num grupo: quanto cada pessoa gastou (pelas contas de cada uma). */
export function MembersCard({ range }: { range: { date_from: string; date_to: string } }) {
  const { data } = useMemberSpending(range, true);
  if (!data || data.length < 2) return null;
  return (
    <Card>
      <h2 className="text-base font-semibold">Quem gastou</h2>
      <p className="mt-0.5 text-xs text-zinc-500">Pelo que cada pessoa importou ou lançou.</p>
      <ul className="mt-4 space-y-3.5">
        {data.map((m) => (
          <li key={m.user_id ?? "outros"}>
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="min-w-0 truncate font-medium text-zinc-800">{m.name}</span>
              <span className="shrink-0 tabular-nums">
                {formatBRL(m.expense)} <span className="text-xs text-zinc-400">{formatPercent(m.share)}</span>
              </span>
            </div>
            <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-zinc-100" aria-hidden="true">
              <div className="h-full rounded-full bg-brand-500" style={{ width: `${Math.max(Number(m.share) * 100, 1)}%` }} />
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
