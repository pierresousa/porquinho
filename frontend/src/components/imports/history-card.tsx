"use client";

import { useState } from "react";

import { Card } from "@/components/ui";
import { formatShortDate } from "@/lib/format";
import { INSTITUTION_LABEL } from "@/lib/labels";
import { useImports, useRevertImport } from "@/lib/queries";
import type { Institution } from "@/lib/types";

export function HistoryCard() {
  const imports = useImports();
  const revert = useRevertImport();
  const [confirmId, setConfirmId] = useState<string | null>(null);

  if (!imports.data || imports.data.length === 0) return null;

  async function onRevert(id: string) {
    if (confirmId !== id) {
      setConfirmId(id);
      return;
    }
    try {
      await revert.mutateAsync(id);
    } finally {
      setConfirmId(null);
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Importações recentes</h2>
      <ul className="mt-3 divide-y divide-zinc-100">
        {imports.data.map((b) => (
          <li key={b.id} className="flex items-center gap-3 py-2.5">
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">
                {b.account.name} · {INSTITUTION_LABEL[b.institution as Institution] ?? b.institution}{" "}
                <span className="text-zinc-400">{b.file_format === "pluggy" ? "Open Finance" : b.file_format.toUpperCase()}</span>
              </span>
              <span className="block text-xs text-zinc-500">
                {new Date(b.created_at).toLocaleDateString("pt-BR")}
                {b.period_start && b.period_end
                  ? ` · ${formatShortDate(b.period_start)} a ${formatShortDate(b.period_end)}`
                  : ""}
                {` · ${b.rows_imported} importados`}
                {b.rows_skipped ? `, ${b.rows_skipped} ignorados` : ""}
              </span>
            </span>
            {b.reverted_at ? (
              <span className="text-xs text-zinc-400">Desfeita</span>
            ) : (
              <button
                type="button"
                onClick={() => onRevert(b.id)}
                disabled={revert.isPending}
                className={`shrink-0 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                  confirmId === b.id ? "bg-red-600 text-white" : "text-zinc-500 hover:bg-zinc-100"
                }`}
              >
                {confirmId === b.id ? "Confirmar" : "Desfazer"}
              </button>
            )}
          </li>
        ))}
      </ul>
      {imports.hasNextPage && (
        <button
          type="button"
          onClick={() => imports.fetchNextPage()}
          disabled={imports.isFetchingNextPage}
          className="mt-2 w-full rounded-lg py-2 text-sm font-medium text-brand-600 hover:bg-brand-50 disabled:opacity-60"
        >
          {imports.isFetchingNextPage ? "Carregando…" : "Mostrar mais"}
        </button>
      )}
    </Card>
  );
}
