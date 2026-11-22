"use client";

import { useState } from "react";

import { Card, SecondaryButton } from "@/components/ui";
import { useApplyRules, useCategorizationRules, useCategorizationStats, useDeleteRule } from "@/lib/queries";

const VISIBLE = 12;

export function CategorizationCard() {
  const stats = useCategorizationStats();
  const rules = useCategorizationRules();
  const apply = useApplyRules();
  const remove = useDeleteRule();
  const [showAll, setShowAll] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const s = stats.data;
  const list = rules.data ?? [];
  const shown = showAll ? list : list.slice(0, VISIBLE);

  async function onApply() {
    setMessage(null);
    try {
      const { updated } = await apply.mutateAsync();
      setMessage(
        updated === 0
          ? "Nenhum lançamento novo pôde ser categorizado."
          : `${updated} lançamento${updated === 1 ? "" : "s"} categorizado${updated === 1 ? "" : "s"}.`,
      );
    } catch {
      setMessage("Não foi possível aplicar as regras agora.");
    }
  }

  return (
    <Card className="lg:col-span-2">
      <h2 id="categorizacao" className="scroll-mt-24 text-base font-semibold">
        Categorização inteligente
      </h2>
      <p className="mt-1 text-sm text-zinc-500">
        Cada categoria que você escolhe ou corrige vira uma regra. Quanto mais você usa, mais o Porquinho acerta.
      </p>

      <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
        <div className="rounded-xl bg-zinc-50 p-3">
          <dt className="text-[11px] text-zinc-500">Regras aprendidas</dt>
          <dd className="text-lg font-semibold">{s?.rules ?? "—"}</dd>
        </div>
        <div className="rounded-xl bg-zinc-50 p-3">
          <dt className="text-[11px] text-zinc-500">Acerto ({s?.days ?? 30} dias)</dt>
          <dd className="text-lg font-semibold text-brand-700">
            {s?.accuracy != null ? `${Math.round(s.accuracy * 100)}%` : "—"}
          </dd>
        </div>
        <div className="rounded-xl bg-zinc-50 p-3">
          <dt className="text-[11px] text-zinc-500">Sem categoria</dt>
          <dd className="text-lg font-semibold">{s?.uncategorized ?? "—"}</dd>
        </div>
      </dl>

      {s && s.uncategorized > 0 && s.rules > 0 && (
        <SecondaryButton className="mt-3" onClick={onApply} disabled={apply.isPending}>
          {apply.isPending ? "Aplicando…" : `✨ Aplicar regras aos ${s.uncategorized} sem categoria`}
        </SecondaryButton>
      )}
      {message && <p className="mt-2 text-sm text-zinc-600">{message}</p>}

      {list.length > 0 && (
        <>
          <h3 className="mt-5 text-sm font-medium">Regras</h3>
          <ul className="mt-2 divide-y divide-zinc-100">
            {shown.map((rule) => (
              <li key={rule.id} className="flex items-center gap-2 py-2 text-sm">
                <span className="min-w-0 flex-1">
                  <span className="block truncate">
                    {rule.match_type === "contains" && (
                      <span className="mr-1.5 rounded bg-brand-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-brand-700">
                        contém
                      </span>
                    )}
                    <span className="font-mono text-xs">{rule.pattern}</span>
                    <span className="mx-1.5 text-zinc-400">→</span>
                    {rule.category.icon ? `${rule.category.icon} ` : ""}
                    {rule.category.name}
                  </span>
                  <span className="block text-xs text-zinc-400">
                    {rule.category_kind === "income" ? "ganho" : "despesa"} · confirmada {rule.confirmations}x
                    {rule.corrections ? ` · corrigida ${rule.corrections}x` : ""}
                  </span>
                </span>
                <button
                  type="button"
                  onClick={() => remove.mutate(rule.id)}
                  aria-label={`Apagar regra ${rule.pattern}`}
                  className="rounded-lg px-2 py-1 text-zinc-400 transition hover:bg-red-50 hover:text-red-600"
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
          {list.length > VISIBLE && (
            <button
              type="button"
              onClick={() => setShowAll((v) => !v)}
              className="mt-2 text-sm font-medium text-brand-600"
            >
              {showAll ? "Mostrar menos" : `Ver todas (${list.length})`}
            </button>
          )}
        </>
      )}
    </Card>
  );
}
