"use client";

import { Card } from "@/components/ui";
import { formatBRL, formatPercent } from "@/lib/format";
import { useMemberSpending } from "@/lib/queries";
import type { MemberSpending } from "@/lib/types";

type Field = "expense" | "income";

function MemberBars({ title, data, field, tone }: { title: string; data: MemberSpending[]; field: Field; tone: string }) {
  const total = data.reduce((sum, m) => sum + Number(m[field]), 0);
  const rows = [...data].sort((a, b) => Number(b[field]) - Number(a[field]));
  return (
    <Card>
      <h2 className="text-base font-semibold">{title}</h2>
      <p className="mt-0.5 text-xs text-zinc-500">
        Pelo que cada pessoa importou ou lançou · total {formatBRL(total)}
      </p>
      <ul className="mt-4 space-y-3.5">
        {rows.map((m) => {
          const share = total > 0 ? Number(m[field]) / total : 0;
          return (
            <li key={m.user_id ?? "outros"}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="min-w-0 truncate font-medium text-zinc-800">{m.name}</span>
                <span className="shrink-0 tabular-nums">
                  {formatBRL(m[field])} <span className="text-xs text-zinc-400">{formatPercent(share)}</span>
                </span>
              </div>
              <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-zinc-100" aria-hidden="true">
                <div className={`h-full rounded-full ${tone}`} style={{ width: `${Math.max(share * 100, 1)}%` }} />
              </div>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

/** Num grupo: quanto cada pessoa ganhou e gastou no período. */
export function MembersCards({ range }: { range: { date_from: string; date_to: string } }) {
  const { data } = useMemberSpending(range, true);
  if (!data || data.length < 2) return null;
  return (
    <>
      <MemberBars title="Quem ganhou" data={data} field="income" tone="bg-emerald-500" />
      <MemberBars title="Quem gastou" data={data} field="expense" tone="bg-brand-500" />
    </>
  );
}
