"use client";

import { useEffect, useState } from "react";

import { Alert, Button, SecondaryButton } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatAmountInput, formatBRL, parseAmount } from "@/lib/format";
import { useCategories, useSaveSplit, useSplitParts } from "@/lib/queries";
import type { Transaction } from "@/lib/types";

type Row = { category_id: string; amount: string };

/** Divide um lançamento em várias categorias (ex.: mercado + farmácia na mesma compra). */
export function SplitEditor({ transaction, onDone }: { transaction: Transaction; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const parts = useSplitParts(transaction.id, open || Boolean(transaction.split_parent_id));
  const categories = useCategories();
  const save = useSaveSplit();
  const [rows, setRows] = useState<Row[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!parts.data) return;
    const loaded = parts.data.parts.map((p) => ({ category_id: p.category?.id ?? "", amount: formatAmountInput(Number(p.amount)) }));
    setRows(loaded.length > 1 ? loaded : [...loaded, { category_id: "", amount: "" }]);
  }, [parts.data]);

  const kind = transaction.kind === "income" ? "income" : "expense";
  const options = (categories.data ?? []).filter((c) => c.kind === kind);
  const total = parts.data ? Number(parts.data.total) : Math.abs(Number(transaction.amount));
  const filled = rows.slice(1).reduce((s, r) => s + (parseAmount(r.amount) ?? 0), 0);
  const first = Math.round((total - filled) * 100) / 100;
  const isSplit = (parts.data?.parts.length ?? 1) > 1;

  if (!open) {
    return (
      <div className="mt-4 border-t border-zinc-100 pt-4">
        <button type="button" onClick={() => setOpen(true)} className="text-sm font-medium text-brand-600">
          {transaction.split_parent_id || isSplit ? "Ver divisão em categorias" : "Dividir em categorias"}
        </button>
        <p className="text-xs text-zinc-500">Ex.: uma compra no mercado que teve farmácia junto.</p>
      </div>
    );
  }

  async function submit(payload: Row[]) {
    setError(null);
    try {
      await save.mutateAsync({
        id: transaction.id,
        parts: payload.map((r) => ({ category_id: r.category_id || null, amount: (parseAmount(r.amount) ?? 0).toFixed(2) })),
      });
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível dividir.");
    }
  }

  const ready = parts.data && first > 0 && rows.slice(1).every((r) => (parseAmount(r.amount) ?? 0) > 0);

  return (
    <div className="mt-4 space-y-3 border-t border-zinc-100 pt-4">
      <p className="text-sm font-medium">Dividir {formatBRL(total)} em categorias</p>
      {error && <Alert>{error}</Alert>}
      {rows.map((r, i) => (
        <div key={i} className="flex items-center gap-2">
          <select
            aria-label={`Categoria da parte ${i + 1}`}
            value={r.category_id}
            onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, category_id: e.target.value } : x)))}
            className="min-w-0 flex-1 rounded-lg border border-zinc-200 bg-white px-2 py-2 text-sm"
          >
            <option value="">Sem categoria</option>
            {options.map((c) => <option key={c.id} value={c.id}>{c.icon ? `${c.icon} ` : ""}{c.name}</option>)}
          </select>
          {i === 0 ? (
            <span className="w-28 text-right text-sm font-semibold tabular-nums" aria-label="Valor da primeira parte (o que sobra)">
              {formatBRL(first)}
            </span>
          ) : (
            <input
              inputMode="decimal"
              aria-label={`Valor da parte ${i + 1}`}
              placeholder="0,00"
              value={r.amount}
              onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, amount: e.target.value } : x)))}
              className="w-28 rounded-lg border border-zinc-200 px-2 py-2 text-right text-sm"
            />
          )}
          {i > 0 && (
            <button type="button" aria-label="Remover parte" onClick={() => setRows(rows.filter((_, j) => j !== i))}
              className="px-1 text-zinc-400 hover:text-zinc-700">×</button>
          )}
        </div>
      ))}
      <p className="text-xs text-zinc-500">A primeira parte fica com o que sobrar do total.</p>
      <div className="flex flex-wrap gap-2">
        {rows.length < 10 && (
          <SecondaryButton type="button" onClick={() => setRows([...rows, { category_id: "", amount: "" }])}>
            + Parte
          </SecondaryButton>
        )}
        <Button type="button" loading={save.isPending} disabled={!ready}
          onClick={() => submit([{ ...rows[0], amount: formatAmountInput(first) }, ...rows.slice(1)])}>
          Salvar divisão
        </Button>
        {isSplit && (
          <SecondaryButton type="button" disabled={save.isPending}
            onClick={() => submit([{ category_id: rows[0]?.category_id ?? "", amount: formatAmountInput(total) }])}>
            Desfazer divisão
          </SecondaryButton>
        )}
      </div>
    </div>
  );
}
