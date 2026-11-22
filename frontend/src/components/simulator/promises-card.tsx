"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatAmountInput, formatBRL, formatMonthShort, parseAmount } from "@/lib/format";
import { useCategories, useCreatePromise, useDeletePromise, usePromises, useUpdatePromise } from "@/lib/queries";

export function PromisesCard() {
  const promises = usePromises();
  const categories = useCategories();
  const create = useCreatePromise();
  const update = useUpdatePromise();
  const remove = useDeletePromise();

  const incomeCats = (categories.data ?? []).filter((c) => c.kind === "income");
  const [open, setOpen] = useState(false);
  const [description, setDescription] = useState("Salário");
  const [amount, setAmount] = useState("");
  const [day, setDay] = useState("5");
  const [categoryId, setCategoryId] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);

  const list = promises.data ?? [];
  const monthlyTotal = list.filter((p) => p.is_active).reduce((s, p) => s + Number(p.amount), 0);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const value = parseAmount(amount);
    if (!value || value <= 0) {
      setError("Informe o valor esperado.");
      return;
    }
    try {
      await create.mutateAsync({
        description: description.trim() || "Salário",
        amount: value.toFixed(2),
        day_of_month: Math.min(Math.max(Number(day) || 1, 1), 31),
        category_id: categoryId || incomeCats.find((c) => c.name === "Salário")?.id || null,
        start_month: start ? `${start}-01` : null,
        end_month: end ? `${end}-01` : null,
      });
      setAmount("");
      setOpen(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Promessa de salário</h2>
          <p className="mt-0.5 text-sm text-zinc-500">
            O que você espera receber todo mês. Base do simulador e da meta enquanto o salário não cai.
          </p>
        </div>
        {!open && (
          <button type="button" onClick={() => setOpen(true)} className="shrink-0 text-sm font-medium text-brand-600">
            + Adicionar
          </button>
        )}
      </div>

      {list.length > 0 && (
        <ul className="mt-3 divide-y divide-zinc-100">
          {list.map((p) => (
            <li key={p.id} className={`flex items-center gap-3 py-2.5 ${p.is_active ? "" : "opacity-50"}`}>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium">
                  {p.category?.icon ? `${p.category.icon} ` : ""}
                  {p.description}
                </span>
                <span className="block text-xs text-zinc-500">
                  todo dia {p.day_of_month} · desde {formatMonthShort(p.start_month.slice(0, 7))}
                  {p.end_month ? ` até ${formatMonthShort(p.end_month.slice(0, 7))}` : ""}
                </span>
              </span>
              <span className="text-sm font-semibold text-emerald-700">{formatBRL(p.amount)}</span>
              <button
                type="button"
                onClick={() => update.mutate({ id: p.id, patch: { is_active: !p.is_active } })}
                className="rounded-lg px-2 py-1 text-xs text-zinc-500 hover:bg-zinc-100"
              >
                {p.is_active ? "Pausar" : "Ativar"}
              </button>
              <button
                type="button"
                onClick={() => {
                  if (confirmId !== p.id) {
                    setConfirmId(p.id);
                    return;
                  }
                  setConfirmId(null);
                  remove.mutate(p.id);
                }}
                className={`rounded-lg px-2 py-1 text-xs ${confirmId === p.id ? "bg-red-600 text-white" : "text-zinc-400 hover:bg-zinc-100"}`}
                aria-label={`Excluir ${p.description}`}
              >
                {confirmId === p.id ? "Confirmar" : "×"}
              </button>
            </li>
          ))}
        </ul>
      )}
      {list.length > 0 && (
        <p className="mt-2 text-right text-xs text-zinc-500">
          Total ativo por mês: <strong className="text-zinc-800">{formatBRL(monthlyTotal)}</strong>
        </p>
      )}
      {promises.isSuccess && list.length === 0 && !open && (
        <p className="mt-3 text-sm text-zinc-500">Nenhuma promessa cadastrada ainda.</p>
      )}

      {open && (
        <form onSubmit={onSubmit} className="mt-4 space-y-3 rounded-xl bg-zinc-50 p-3.5" noValidate>
          {error && <Alert>{error}</Alert>}
          <div className="grid grid-cols-2 gap-3">
            <Field id="p-desc" label="Descrição" value={description} maxLength={120} onChange={(e) => setDescription(e.target.value)} />
            <Field
              id="p-amount"
              label="Valor (R$)"
              inputMode="decimal"
              placeholder="0,00"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              onBlur={() => {
                const v = parseAmount(amount);
                if (v !== null) setAmount(formatAmountInput(v));
              }}
            />
            <Field id="p-day" label="Dia do pagamento" inputMode="numeric" value={day} onChange={(e) => setDay(e.target.value.replace(/\D/g, ""))} />
            <SelectField id="p-cat" label="Categoria" value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
              <option value="">Salário (padrão)</option>
              {incomeCats.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.icon ? `${c.icon} ` : ""}
                  {c.name}
                </option>
              ))}
            </SelectField>
            <Field id="p-start" label="A partir de" type="month" value={start} onChange={(e) => setStart(e.target.value)} />
            <Field id="p-end" label="Até (opcional)" type="month" value={end} onChange={(e) => setEnd(e.target.value)} />
          </div>
          <p className="text-xs text-zinc-500">
            Ganhos pontuais (PLR, 13º) entram como uma promessa com o mesmo mês de início e fim.
          </p>
          <div className="flex gap-2">
            <Button type="submit" loading={create.isPending}>
              Salvar
            </Button>
            <button type="button" onClick={() => setOpen(false)} className="px-3 text-sm text-zinc-500">
              Cancelar
            </button>
          </div>
        </form>
      )}
    </Card>
  );
}
