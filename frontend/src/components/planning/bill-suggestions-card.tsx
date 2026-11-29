"use client";

import { useState } from "react";

import { Card } from "@/components/ui";
import { formatBRL } from "@/lib/format";
import { useBillSuggestions, useCreateBill, useDismissBillSuggestion } from "@/lib/queries";

/** Lançamentos que se repetem todo mês com valor parecido: um toque para virar conta fixa. */
export function BillSuggestionsCard() {
  const { data } = useBillSuggestions();
  const create = useCreateBill();
  const dismiss = useDismissBillSuggestion();
  const [busy, setBusy] = useState<string | null>(null);
  if (!data || data.length === 0) return null;

  return (
    <Card className="lg:col-span-2">
      <h2 className="text-base font-semibold">Parece conta fixa</h2>
      <p className="mt-0.5 text-sm text-zinc-500">
        Estes lançamentos aparecem todo mês com valor parecido. Cadastre para entrarem na projeção.
      </p>
      <ul className="mt-3 divide-y divide-zinc-100">
        {data.map((s) => (
          <li key={s.key} className="flex flex-wrap items-center gap-3 py-3">
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-zinc-900">
                {s.category?.icon ? `${s.category.icon} ` : ""}{s.description}
              </p>
              <p className="text-xs text-zinc-500">
                cerca de {formatBRL(s.median)} todo dia {s.day_of_month} · apareceu em {s.months} dos últimos 6 meses
              </p>
            </div>
            <div className="flex shrink-0 gap-2">
              <button
                type="button"
                disabled={busy === s.key}
                onClick={async () => {
                  setBusy(s.key);
                  try {
                    await create.mutateAsync({
                      description: s.description, amount: s.median, day_of_month: s.day_of_month,
                      category_id: s.category?.id ?? null, start_month: null, end_month: null,
                    });
                  } finally {
                    setBusy(null);
                  }
                }}
                className="rounded-xl bg-brand-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
              >
                Cadastrar
              </button>
              <button
                type="button"
                disabled={busy === s.key}
                onClick={() => dismiss.mutate(s.key)}
                className="rounded-xl border border-zinc-200 px-3 py-1.5 text-sm text-zinc-600 hover:border-zinc-300"
              >
                Não é
              </button>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
