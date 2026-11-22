"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatAmountInput, formatBRL, formatMonthShort, parseAmount } from "@/lib/format";
import { useBills, useCategories, useCreateBill, useDeleteBill, useUpdateBill } from "@/lib/queries";
import type { Bill } from "@/lib/types";

const SUGGESTIONS = ["Aluguel", "Condomínio", "Luz", "Água", "Internet", "Celular", "Gás", "Plano de saúde", "Escola"];

export function BillsCard() {
  const bills = useBills();
  const categories = useCategories();
  const create = useCreateBill();
  const update = useUpdateBill();
  const remove = useDeleteBill();

  const expenseCats = (categories.data ?? []).filter((c) => c.kind === "expense");
  const [editing, setEditing] = useState<Bill | "new" | null>(null);
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  const [day, setDay] = useState("10");
  const [categoryId, setCategoryId] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);

  const list = bills.data ?? [];
  const total = list.filter((b) => b.is_active).reduce((s, b) => s + Number(b.amount), 0);

  function openForm(bill: Bill | "new", preset?: string) {
    setError(null);
    setEditing(bill);
    if (bill === "new") {
      setDescription(preset ?? "");
      setAmount("");
      setDay("10");
      setCategoryId(expenseCats.find((c) => c.name === (preset === "Aluguel" || preset === "Condomínio" ? "Moradia" : "Contas da casa"))?.id ?? "");
      setStart("");
      setEnd("");
    } else {
      setDescription(bill.description);
      setAmount(formatAmountInput(Number(bill.amount)));
      setDay(String(bill.day_of_month));
      setCategoryId(bill.category?.id ?? "");
      setStart(bill.start_month.slice(0, 7));
      setEnd(bill.end_month?.slice(0, 7) ?? "");
    }
  }

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const value = parseAmount(amount);
    if (!description.trim()) {
      setError("Dê um nome para a conta.");
      return;
    }
    if (!value || value <= 0) {
      setError("Informe o valor médio por mês.");
      return;
    }
    const input = {
      description: description.trim(),
      amount: value.toFixed(2),
      day_of_month: Math.min(Math.max(Number(day) || 1, 1), 31),
      category_id: categoryId || null,
      start_month: start ? `${start}-01` : null,
      end_month: end ? `${end}-01` : null,
    };
    try {
      if (editing === "new") await create.mutateAsync(input);
      else if (editing) await update.mutateAsync({ id: editing.id, patch: input });
      setEditing(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Contas fixas</h2>
          <p className="mt-0.5 text-sm text-zinc-500">
            Despesas que se repetem todo mês. Use um valor médio para as que variam (luz, água).
          </p>
        </div>
        {!editing && (
          <button type="button" onClick={() => openForm("new")} className="shrink-0 text-sm font-medium text-brand-600">
            + Adicionar
          </button>
        )}
      </div>

      {list.length > 0 && (
        <ul className="mt-3 divide-y divide-zinc-100">
          {list.map((b) => (
            <li key={b.id} className={`flex items-center gap-2 py-2.5 ${b.is_active ? "" : "opacity-50"}`}>
              <button type="button" onClick={() => openForm(b)} className="min-w-0 flex-1 text-left">
                <span className="block truncate text-sm font-medium">
                  {b.category?.icon ? `${b.category.icon} ` : ""}
                  {b.description}
                </span>
                <span className="block text-xs text-zinc-500">
                  todo dia {b.day_of_month} · desde {formatMonthShort(b.start_month.slice(0, 7))}
                  {b.end_month ? ` até ${formatMonthShort(b.end_month.slice(0, 7))}` : ""}
                </span>
              </button>
              <span className="text-sm font-semibold">{formatBRL(b.amount)}</span>
              <button
                type="button"
                onClick={() => update.mutate({ id: b.id, patch: { is_active: !b.is_active } })}
                className="rounded-lg px-2 py-1 text-xs text-zinc-500 hover:bg-zinc-100"
              >
                {b.is_active ? "Pausar" : "Ativar"}
              </button>
              <button
                type="button"
                onClick={() => {
                  if (confirmId !== b.id) {
                    setConfirmId(b.id);
                    return;
                  }
                  setConfirmId(null);
                  remove.mutate(b.id);
                }}
                className={`rounded-lg px-2 py-1 text-xs ${confirmId === b.id ? "bg-red-600 text-white" : "text-zinc-400 hover:bg-zinc-100"}`}
                aria-label={`Excluir ${b.description}`}
              >
                {confirmId === b.id ? "Confirmar" : "×"}
              </button>
            </li>
          ))}
        </ul>
      )}
      {list.length > 0 && (
        <p className="mt-2 text-right text-xs text-zinc-500">
          Total ativo por mês: <strong className="text-zinc-800">{formatBRL(total)}</strong>
        </p>
      )}

      {bills.isSuccess && list.length === 0 && !editing && (
        <div className="mt-3">
          <p className="text-sm text-zinc-500">Comece pelas mais comuns:</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => openForm("new", s)}
                className="rounded-full border border-zinc-200 px-3 py-1 text-sm text-zinc-700 hover:border-brand-300"
              >
                + {s}
              </button>
            ))}
          </div>
        </div>
      )}

      {editing && (
        <form onSubmit={onSubmit} className="mt-4 space-y-3 rounded-xl bg-zinc-50 p-3.5" noValidate>
          {error && <Alert>{error}</Alert>}
          <div className="grid grid-cols-2 gap-3">
            <Field id="bill-desc" label="Conta" placeholder="Ex.: Internet" value={description} maxLength={120} onChange={(e) => setDescription(e.target.value)} />
            <Field
              id="bill-amount"
              label="Valor por mês (R$)"
              inputMode="decimal"
              placeholder="0,00"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              onBlur={() => {
                const v = parseAmount(amount);
                if (v !== null) setAmount(formatAmountInput(v));
              }}
            />
            <Field id="bill-day" label="Vencimento (dia)" inputMode="numeric" value={day} onChange={(e) => setDay(e.target.value.replace(/\D/g, ""))} />
            <SelectField id="bill-cat" label="Categoria" value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
              <option value="">Sem categoria</option>
              {expenseCats.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.icon ? `${c.icon} ` : ""}
                  {c.name}
                </option>
              ))}
            </SelectField>
            <Field id="bill-start" label="A partir de" type="month" value={start} onChange={(e) => setStart(e.target.value)} />
            <Field id="bill-end" label="Até (opcional)" type="month" value={end} onChange={(e) => setEnd(e.target.value)} />
          </div>
          <p className="text-xs text-zinc-500">
            Não cadastre aqui a prestação de financiamentos — ela entra sozinha pela aba Financiamentos.
          </p>
          <div className="flex gap-2">
            <Button type="submit" loading={create.isPending || update.isPending}>
              Salvar
            </Button>
            <button type="button" onClick={() => setEditing(null)} className="px-3 text-sm text-zinc-500">
              Cancelar
            </button>
          </div>
        </form>
      )}
    </Card>
  );
}
