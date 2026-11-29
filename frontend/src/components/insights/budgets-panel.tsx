"use client";

import { useState, type FormEvent } from "react";

import { BudgetBar } from "@/components/insights/budget-bar";
import { MonthPicker } from "@/components/month-picker";
import { Alert, Button, Card, Field, SecondaryButton, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { addMonths, formatAmountInput, formatBRL, monthRange, parseAmount } from "@/lib/format";
import { useBudgets, useCategories, useDeleteBudget, useSetBudget } from "@/lib/queries";
import type { CategoryBudget } from "@/lib/types";

function BudgetRow({ budget, editable }: { budget: CategoryBudget; editable: boolean }) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(formatAmountInput(Number(budget.amount)));
  const save = useSetBudget();
  const remove = useDeleteBudget();
  const id = budget.category!.id;

  if (editing) {
    return (
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          const amount = parseAmount(value);
          if (!amount || amount <= 0) return;
          await save.mutateAsync({ categoryId: id, amount: amount.toFixed(2) });
          setEditing(false);
        }}
      >
        <div className="w-40">
          <Field id={`budget-${id}`} label={`Limite de ${budget.category?.name}`} inputMode="decimal" value={value}
            onChange={(e) => setValue(e.target.value)} />
        </div>
        <Button type="submit" loading={save.isPending}>Salvar</Button>
        <SecondaryButton type="button" onClick={() => setEditing(false)}>Cancelar</SecondaryButton>
        <button type="button" className="px-2 py-2 text-sm text-zinc-400 hover:text-red-600" onClick={() => remove.mutate(id)}>
          Remover
        </button>
      </form>
    );
  }
  return (
    <div className="group">
      <BudgetBar budget={budget} />
      <div className="mt-0.5 flex gap-3 text-xs text-zinc-400">
        <span>média: {formatBRL(budget.average)}</span>
        {editable && (
          <button type="button" className="text-brand-600" onClick={() => setEditing(true)}>Alterar</button>
        )}
      </div>
    </div>
  );
}

export function BudgetsPanel() {
  const [month, setMonth] = useState(() => addMonths(new Date(), 0));
  const key = monthRange(month).from.slice(0, 7);
  const budgets = useBudgets(key);
  const categories = useCategories();
  const save = useSetBudget();
  const [categoryId, setCategoryId] = useState("");
  const [amount, setAmount] = useState("");
  const [error, setError] = useState<string | null>(null);
  const data = budgets.data;
  const budgeted = new Set(data?.budgets.map((b) => b.category?.id));
  const options = (categories.data ?? []).filter((c) => c.kind === "expense" && !budgeted.has(c.id));

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const value = parseAmount(amount);
    if (!categoryId) return setError("Escolha a categoria.");
    if (!value || value <= 0) return setError("Informe o limite do mês.");
    try {
      await save.mutateAsync({ categoryId, amount: value.toFixed(2) });
      setCategoryId("");
      setAmount("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar o orçamento.");
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold">Orçamento do mês</h2>
            {data && data.budgets.length > 0 && (
              <p className="mt-0.5 text-sm text-zinc-500">
                {formatBRL(data.total_spent)} de {formatBRL(data.total_budget)} nas categorias com limite
                {data.current && data.day && ` · dia ${data.day} de ${data.days_in_month}`}
              </p>
            )}
          </div>
          <MonthPicker month={month} onChange={setMonth} />
        </div>
        {budgets.isLoading ? (
          <div className="mt-4 h-24 animate-pulse rounded-xl bg-zinc-100" />
        ) : !data || data.budgets.length === 0 ? (
          <p className="mt-4 text-sm text-zinc-500">
            Nenhum limite ainda. Escolha as categorias em que você quer gastar menos (restaurantes, compras, lazer) e
            defina quanto cabe por mês. Você vê a barra encher e recebe um aviso a partir de 80%.
          </p>
        ) : (
          <ul className="mt-5 space-y-5">
            {data.budgets.map((b) => (
              <li key={b.category?.id}><BudgetRow budget={b} editable /></li>
            ))}
          </ul>
        )}
      </Card>

      <div className="space-y-4">
        <Card>
          <h2 className="text-base font-semibold">Novo limite</h2>
          <form onSubmit={onSubmit} className="mt-3 space-y-3">
            <SelectField id="budget-category" label="Categoria" value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
              <option value="">Escolha…</option>
              {options.map((c) => (
                <option key={c.id} value={c.id}>{c.icon ? `${c.icon} ` : ""}{c.name}</option>
              ))}
            </SelectField>
            <Field id="budget-amount" label="Limite por mês (R$)" inputMode="decimal" placeholder="0,00" value={amount}
              onChange={(e) => setAmount(e.target.value)} />
            {error && <Alert>{error}</Alert>}
            <Button type="submit" loading={save.isPending} className="w-full">Salvar limite</Button>
          </form>
        </Card>

        {data && data.suggestions.length > 0 && (
          <Card>
            <h2 className="text-base font-semibold">Sugestões</h2>
            <p className="mt-0.5 text-sm text-zinc-500">Pela sua média dos últimos meses. Toque para usar.</p>
            <ul className="mt-3 space-y-2">
              {data.suggestions.map((s) => (
                <li key={s.category?.id}>
                  <button
                    type="button"
                    onClick={() => s.category && save.mutate({ categoryId: s.category.id, amount: s.suggested })}
                    className="flex w-full items-center justify-between gap-3 rounded-xl border border-zinc-200 px-3 py-2 text-left text-sm hover:border-brand-300"
                  >
                    <span className="min-w-0 truncate">
                      {s.category?.icon ? `${s.category.icon} ` : ""}{s.category?.name}
                      <span className="block text-xs text-zinc-500">média {formatBRL(s.average)}</span>
                    </span>
                    <span className="shrink-0 font-medium text-brand-700">{formatBRL(s.suggested)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>
    </div>
  );
}
