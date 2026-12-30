"use client";

import { useMemo, useState } from "react";

import { Alert, Button, Card, SecondaryButton } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatBRL, formatShortDate } from "@/lib/format";
import { INSTITUTION_LABEL, KIND_LABEL } from "@/lib/labels";
import { isLearned, useCategories, useCommitImport } from "@/lib/queries";
import type { Category, ImportPreview, ImportPreviewItem, Institution, TransactionKind } from "@/lib/types";

type Row = ImportPreviewItem & { selected: boolean };

const STATUS_LABEL = {
  duplicate: "Já importado",
  possible_duplicate: "Possível duplicata",
} as const;

function kindOptions(amount: number): TransactionKind[] {
  return amount < 0
    ? ["expense", "transfer", "investment", "card_payment"]
    : ["income", "refund", "transfer", "investment", "card_payment"];
}

function categoryKind(kind: TransactionKind): "income" | "expense" | null {
  if (kind === "income") return "income";
  if (kind === "expense" || kind === "refund") return "expense";
  return null;
}

function formatPeriod(p: ImportPreview) {
  if (!p.period_start || !p.period_end) return "";
  return `${formatShortDate(p.period_start)} a ${formatShortDate(p.period_end)}`;
}

export function ReviewStep({
  preview,
  onCancel,
  onDone,
}: {
  preview: ImportPreview;
  onCancel: () => void;
  onDone: (result: { imported: number; skipped: number }) => void;
}) {
  const categories = useCategories();
  const commit = useCommitImport();
  const [error, setError] = useState<string | null>(null);
  const [rows, setRows] = useState<Row[]>(() =>
    preview.items.map((item) => ({ ...item, selected: item.status === "new" })),
  );

  const byKind = useMemo(() => {
    const all = categories.data ?? [];
    return {
      income: all.filter((c) => c.kind === "income"),
      expense: all.filter((c) => c.kind === "expense"),
    } satisfies Record<"income" | "expense", Category[]>;
  }, [categories.data]);

  const selectedRows = rows.filter((r) => r.selected);
  const learnedCount = preview.items.filter((i) => isLearned(i.suggestion_source)).length;
  const totalOut = selectedRows
    .filter((r) => r.kind === "expense" || r.kind === "refund")
    .reduce((sum, r) => sum - Number(r.amount), 0);
  const totalIn = selectedRows.filter((r) => r.kind === "income").reduce((s, r) => s + Number(r.amount), 0);

  function update(index: number, patch: Partial<Row>) {
    setRows((current) => current.map((r, i) => (i === index ? { ...r, ...patch } : r)));
  }

  function changeKind(index: number, kind: TransactionKind) {
    const row = rows[index];
    const oldCat = categoryKind(row.kind);
    const newCat = categoryKind(kind);
    update(index, { kind, category_id: oldCat === newCat ? row.category_id : null });
  }

  function toggleAll(value: boolean) {
    setRows((current) => current.map((r) => (r.status === "duplicate" ? r : { ...r, selected: value })));
  }

  async function onConfirm() {
    setError(null);
    try {
      const result = await commit.mutateAsync({
        account_id: preview.account_id,
        institution: preview.institution,
        statement_kind: preview.statement_kind,
        file_format: preview.file_format,
        file_sha256: preview.file_sha256,
        period_start: preview.period_start,
        period_end: preview.period_end,
        balance_date: preview.balance_date ?? null,
        balance_amount: preview.balance_amount ?? null,
        items: selectedRows.map(({ selected: _s, status: _st, ...item }) => item),
      });
      onDone(result);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível importar.");
    }
  }

  const institution =
    INSTITUTION_LABEL[preview.institution as Institution] ?? preview.institution;

  return (
    <div className="space-y-4 pb-24">
      <Card>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-base font-semibold">
            {institution} · {preview.statement_kind === "credit_card" ? "Fatura do cartão" : "Conta corrente"}
          </h2>
          <span className="text-xs uppercase text-zinc-500">
            {preview.file_format} · {formatPeriod(preview)}
          </span>
        </div>
        <div className="mt-3 flex flex-wrap gap-2 text-xs">
          <span className="rounded-full bg-zinc-100 px-2.5 py-1">{preview.counts.total} lançamentos</span>
          <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-700">{preview.counts.new} novos</span>
          {preview.counts.duplicate > 0 && (
            <span className="rounded-full bg-zinc-100 px-2.5 py-1 text-zinc-500">
              {preview.counts.duplicate} já importados
            </span>
          )}
          {preview.balance_amount && preview.balance_date && (
            <span className="rounded-full bg-sky-50 px-2.5 py-1 text-sky-800">
              saldo do extrato: {formatBRL(preview.balance_amount)} em {formatShortDate(preview.balance_date)}
            </span>
          )}
          {preview.counts.possible_duplicate > 0 && (
            <span className="rounded-full bg-amber-50 px-2.5 py-1 text-amber-700">
              {preview.counts.possible_duplicate} possíveis duplicatas
            </span>
          )}
        </div>
        {learnedCount > 0 && (
          <p className="mt-3 text-xs text-brand-700">
            ✨ {learnedCount} lançamento{learnedCount === 1 ? "" : "s"} categorizado{learnedCount === 1 ? "" : "s"} com
            base no seu histórico.
          </p>
        )}
        {preview.warnings.length > 0 && (
          <ul className="mt-3 space-y-1 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
            {preview.warnings.map((w) => (
              <li key={w}>⚠️ {w}</li>
            ))}
          </ul>
        )}
        <p className="mt-3 text-xs text-zinc-500">
          Revise tipo e categoria antes de importar. Transferências e pagamentos de fatura não contam como
          ganho nem despesa.
        </p>
      </Card>

      {error && <Alert>{error}</Alert>}

      <div className="flex items-center justify-between px-1 text-sm">
        <span className="text-zinc-500">{selectedRows.length} selecionados</span>
        <div className="flex gap-3">
          <button type="button" className="font-medium text-brand-600" onClick={() => toggleAll(true)}>
            Marcar todos
          </button>
          <button type="button" className="font-medium text-zinc-500" onClick={() => toggleAll(false)}>
            Desmarcar
          </button>
        </div>
      </div>

      <ul className="divide-y divide-zinc-100 overflow-hidden rounded-2xl border border-zinc-200 bg-white">
        {rows.map((row, index) => {
          const amount = Number(row.amount);
          const catKind = categoryKind(row.kind);
          const disabled = row.status === "duplicate";
          return (
            <li
              key={row.dedup_hash}
              className={`grid grid-cols-[auto_1fr_auto] items-start gap-x-3 gap-y-2 px-3.5 py-3 md:grid-cols-[auto_4.5rem_1fr_11rem_13rem_7rem] md:items-center ${
                disabled ? "bg-zinc-50 opacity-60" : row.selected ? "" : "bg-zinc-50/60"
              }`}
            >
              <input
                type="checkbox"
                aria-label={`Importar ${row.description}`}
                checked={row.selected}
                disabled={disabled}
                onChange={(e) => update(index, { selected: e.target.checked })}
                className="mt-1 h-4 w-4 accent-brand-600 md:mt-0"
              />
              <span className="hidden text-xs text-zinc-500 md:block">{formatShortDate(row.date)}</span>
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">{row.description}</p>
                <p className="text-xs text-zinc-500">
                  <span className="md:hidden">{formatShortDate(row.date)} · </span>
                  {row.installment_no && row.installment_total
                    ? `Parcela ${row.installment_no}/${row.installment_total} · `
                    : ""}
                  {isLearned(row.suggestion_source) && row.category_id === row.suggested_category_id && (
                    <span className="text-brand-700">✨ aprendido · </span>
                  )}
                  {row.suggestion_source === "installment" && row.category_id === row.suggested_category_id && (
                    <span className="text-brand-700">mesma categoria das parcelas anteriores · </span>
                  )}
                  {row.status !== "new" ? (
                    <span className={row.status === "duplicate" ? "" : "font-medium text-amber-700"}>
                      {STATUS_LABEL[row.status]}
                    </span>
                  ) : (
                    row.notes ?? ""
                  )}
                </p>
              </div>
              <span
                className={`text-right text-sm font-semibold md:order-last ${
                  row.kind === "transfer" || row.kind === "card_payment" || row.kind === "investment"
                    ? "text-zinc-500"
                    : amount < 0
                      ? "text-zinc-900"
                      : "text-emerald-600"
                }`}
              >
                {formatBRL(amount)}
              </span>
              <select
                aria-label="Tipo"
                value={row.kind}
                disabled={disabled}
                onChange={(e) => changeKind(index, e.target.value as TransactionKind)}
                className="col-span-3 col-start-1 rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-xs md:col-span-1 md:col-start-auto"
              >
                {kindOptions(amount).map((k) => (
                  <option key={k} value={k}>
                    {KIND_LABEL[k]}
                  </option>
                ))}
              </select>
              <select
                aria-label="Categoria"
                value={row.category_id ?? ""}
                disabled={disabled || catKind === null}
                onChange={(e) => update(index, { category_id: e.target.value || null })}
                className="col-span-3 col-start-1 rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-xs disabled:bg-zinc-50 md:col-span-1 md:col-start-auto"
              >
                <option value="">{catKind === null ? "—" : "Sem categoria"}</option>
                {catKind &&
                  byKind[catKind].map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.icon ? `${c.icon} ` : ""}
                      {c.name}
                    </option>
                  ))}
              </select>
            </li>
          );
        })}
      </ul>

      {/* Barra de confirmação fixa */}
      <div data-bottom-bar className="fixed inset-x-0 bottom-[calc(4.25rem+env(safe-area-inset-bottom))] z-10 border-t border-zinc-200 bg-white/95 px-4 py-3 backdrop-blur md:bottom-0 md:left-64">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3">
          <div className="min-w-0 text-xs text-zinc-500">
            <span className="font-medium text-zinc-800">{selectedRows.length} lançamentos</span>
            <span className="hidden sm:inline">
              {" "}
              · despesas {formatBRL(totalOut)} · ganhos {formatBRL(totalIn)}
            </span>
          </div>
          <div className="flex shrink-0 gap-2">
            <SecondaryButton onClick={onCancel}>Cancelar</SecondaryButton>
            <Button onClick={onConfirm} loading={commit.isPending} disabled={selectedRows.length === 0}>
              Importar
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
