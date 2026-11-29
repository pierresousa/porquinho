"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, SecondaryButton } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { formatAmountInput, formatBRL, formatShortDate, parseAmount } from "@/lib/format";
import { useGoalAction, useGoals } from "@/lib/queries";
import type { GoalsData, SavingsGoal } from "@/lib/types";

const STATUS = {
  achieved: { label: "Alcançado", tone: "bg-emerald-50 text-emerald-700" },
  on_track: { label: "No ritmo", tone: "bg-sky-50 text-sky-700" },
  late: { label: "Atrasado", tone: "bg-amber-50 text-amber-800" },
  overdue: { label: "Prazo passou", tone: "bg-rose-50 text-rose-700" },
};
const FITS = {
  yes: "border-emerald-200 bg-emerald-50 text-emerald-900",
  tight: "border-amber-200 bg-amber-50 text-amber-900",
  no: "border-rose-200 bg-rose-50 text-rose-900",
};

function message(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback;
}

function GoalForm({ goal, onDone }: { goal?: SavingsGoal; onDone: () => void }) {
  const save = useGoalAction((body: object) =>
    goal
      ? api<GoalsData>(`/goals/${goal.id}`, { method: "PATCH", json: body })
      : api<GoalsData>("/goals", { method: "POST", json: body }),
  );
  const [name, setName] = useState(goal?.name ?? "");
  const [icon, setIcon] = useState(goal?.icon ?? "");
  const [target, setTarget] = useState(goal ? formatAmountInput(Number(goal.target_amount)) : "");
  const [date, setDate] = useState(goal?.target_date ?? "");
  // "Já guardado" é só a parte fora da reserva; a da reserva vem dos aportes ligados ao objetivo.
  const [saved, setSaved] = useState(
    goal ? formatAmountInput(Number(goal.saved_amount) - Number(goal.reserve_amount)) : "",
  );
  const [inReserve, setInReserve] = useState(goal?.in_reserve ?? false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const amount = parseAmount(target);
    if (!name.trim()) return setError("Dê um nome ao objetivo.");
    if (!amount || amount <= 0) return setError("Quanto você quer juntar?");
    if (!date) return setError("Até quando?");
    try {
      await save.mutateAsync({
        name: name.trim(), icon: icon.trim() || null, target_amount: amount.toFixed(2), target_date: date,
        saved_amount: (parseAmount(saved) ?? 0).toFixed(2),
        in_reserve: inReserve,
      });
      onDone();
    } catch (err) {
      setError(message(err, "Não foi possível salvar o objetivo."));
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-3 space-y-3">
      <div className="grid grid-cols-[4rem_1fr] gap-3">
        <Field id={`goal-icon-${goal?.id ?? "new"}`} label="Ícone" placeholder="✈️" value={icon} maxLength={4}
          onChange={(e) => setIcon(e.target.value)} />
        <Field id={`goal-name-${goal?.id ?? "new"}`} label="Objetivo" placeholder="Viagem de férias" value={name}
          maxLength={80} onChange={(e) => setName(e.target.value)} />
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field id={`goal-target-${goal?.id ?? "new"}`} label="Quanto (R$)" inputMode="decimal" placeholder="0,00"
          value={target} onChange={(e) => setTarget(e.target.value)} />
        <Field id={`goal-date-${goal?.id ?? "new"}`} label="Até quando" type="date" value={date}
          onChange={(e) => setDate(e.target.value)} />
        <Field id={`goal-saved-${goal?.id ?? "new"}`} label={inReserve ? "Guardado fora da reserva (R$)" : "Já guardado (R$)"}
          inputMode="decimal" placeholder="0,00" value={saved} onChange={(e) => setSaved(e.target.value)} />
      </div>
      <label className="flex items-start gap-2 text-sm text-zinc-700">
        <input type="checkbox" checked={inReserve} onChange={(e) => setInReserve(e.target.checked)}
          className="mt-0.5 h-4 w-4 rounded border-zinc-300 accent-brand-600" />
        <span>
          Guardar na reserva
          <span className="block text-xs text-zinc-500">
            O que você guardar aqui vira aporte na reserva, separado da parte de emergência. Aportes feitos na
            reserva também podem ir para este objetivo.
          </span>
        </span>
      </label>
      {error && <Alert>{error}</Alert>}
      <div className="flex gap-2">
        <Button type="submit" loading={save.isPending}>{goal ? "Salvar" : "Criar objetivo"}</Button>
        <SecondaryButton type="button" onClick={onDone}>Cancelar</SecondaryButton>
      </div>
    </form>
  );
}

function GoalCard({ goal }: { goal: SavingsGoal }) {
  const [editing, setEditing] = useState(false);
  const [depositing, setDepositing] = useState<"in" | "out" | null>(null);
  const [value, setValue] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const deposit = useGoalAction((amount: string) =>
    api<GoalsData>(`/goals/${goal.id}/deposit`, { method: "POST", json: { amount } }),
  );
  const remove = useGoalAction((id: string) => api<void>(`/goals/${id}`, { method: "DELETE" }));
  const status = STATUS[goal.status];
  const pct = Math.round(Number(goal.progress) * 100);

  return (
    <Card>
      <div className="flex items-start gap-3">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-brand-50 text-2xl" aria-hidden="true">
          {goal.icon || "🎯"}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="truncate font-semibold text-zinc-900">{goal.name}</h3>
            <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${status.tone}`}>{status.label}</span>
          </div>
          <p className="text-xs text-zinc-500">
            {formatBRL(goal.target_amount)} até {formatShortDate(goal.target_date)}
          </p>
        </div>
      </div>

      <div className="mt-4 flex items-baseline justify-between text-sm">
        <span className="font-semibold tabular-nums">{formatBRL(goal.saved_amount)}</span>
        <span className="text-zinc-500">{pct}%</span>
      </div>
      {goal.in_reserve && (
        <p className="text-xs text-zinc-500">
          {formatBRL(goal.reserve_amount)} na reserva
          {Number(goal.saved_amount) > Number(goal.reserve_amount) &&
            ` · ${formatBRL(Number(goal.saved_amount) - Number(goal.reserve_amount))} fora`}
        </p>
      )}
      <div className="mt-1.5 h-2.5 overflow-hidden rounded-full bg-zinc-100" role="progressbar" aria-valuenow={pct}
        aria-valuemin={0} aria-valuemax={100} aria-label={`${goal.name}: ${pct}% guardado`}>
        <div className="h-full rounded-full bg-brand-500" style={{ width: `${Math.max(pct, 2)}%` }} />
      </div>
      {goal.status !== "achieved" && (
        <p className="mt-2 text-sm text-zinc-700">
          {goal.status === "overdue"
            ? `Faltam ${formatBRL(goal.remaining)}. Ajuste o prazo para recalcular.`
            : <>Guarde <strong>{formatBRL(goal.monthly_needed)}</strong> por mês nos próximos {goal.months_left} {goal.months_left === 1 ? "mês" : "meses"}.</>}
        </p>
      )}

      {editing ? (
        <GoalForm goal={goal} onDone={() => setEditing(false)} />
      ) : depositing ? (
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={async (e) => {
            e.preventDefault();
            setError(null);
            const amount = parseAmount(value);
            if (!amount || amount <= 0) return setError("Informe o valor.");
            try {
              await deposit.mutateAsync((depositing === "out" ? -amount : amount).toFixed(2));
              setDepositing(null);
              setValue("");
            } catch (err) {
              setError(message(err, "Não foi possível salvar."));
            }
          }}
        >
          <div className="w-36">
            <Field id={`goal-dep-${goal.id}`} label={depositing === "in" ? "Guardei (R$)" : "Retirei (R$)"}
              inputMode="decimal" value={value} onChange={(e) => setValue(e.target.value)} />
          </div>
          <Button type="submit" loading={deposit.isPending}>Salvar</Button>
          <SecondaryButton type="button" onClick={() => setDepositing(null)}>Cancelar</SecondaryButton>
        </form>
      ) : (
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-sm">
          <button type="button" className="font-medium text-brand-600" onClick={() => setDepositing("in")}>Guardei dinheiro</button>
          {Number(goal.saved_amount) > 0 && (
            <button type="button" className="text-zinc-500 hover:text-zinc-800" onClick={() => setDepositing("out")}>Retirei</button>
          )}
          <button type="button" className="text-zinc-500 hover:text-zinc-800" onClick={() => setEditing(true)}>Editar</button>
          {confirm ? (
            <button type="button" className="font-medium text-red-600" onClick={() => remove.mutate(goal.id)}>Confirmar exclusão</button>
          ) : (
            <button type="button" className="text-zinc-400 hover:text-red-600" onClick={() => setConfirm(true)}>Excluir</button>
          )}
        </div>
      )}
      {error && <div className="mt-2"><Alert>{error}</Alert></div>}
    </Card>
  );
}

export function GoalsPanel() {
  const { data, isLoading } = useGoals();
  const [adding, setAdding] = useState(false);

  return (
    <div className="space-y-4">
      {data && (
        <div className={`rounded-2xl border px-5 py-4 text-sm ${data.fits ? FITS[data.fits] : "border-zinc-200 bg-white text-zinc-700"}`}>
          <p className="font-medium">{data.text}</p>
          {data.fits && (
            <p className="mt-1 text-xs opacity-80">
              A sobra vem da projeção: ganhos − contas fixas − parcelas − financiamentos − dia a dia.
            </p>
          )}
        </div>
      )}

      <div className="flex justify-end">
        {!adding && <Button onClick={() => setAdding(true)}>Novo objetivo</Button>}
      </div>
      {adding && (
        <Card>
          <h2 className="text-base font-semibold">Novo objetivo</h2>
          <GoalForm onDone={() => setAdding(false)} />
        </Card>
      )}

      {isLoading ? (
        <div className="h-32 animate-pulse rounded-2xl bg-zinc-100" />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data?.goals.map((g) => <GoalCard key={g.id} goal={g} />)}
        </div>
      )}
    </div>
  );
}
