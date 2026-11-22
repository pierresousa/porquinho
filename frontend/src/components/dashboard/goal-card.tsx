"use client";

import { useState, type FormEvent } from "react";

import { Button, Card, SecondaryButton } from "@/components/ui";
import { useAuth } from "@/lib/auth-context";
import { formatBRL, formatPercent } from "@/lib/format";
import { useUpdateSavingsGoal } from "@/lib/queries";
import type { Dashboard, GoalStatus } from "@/lib/types";

const STATUS: Record<
  Extract<GoalStatus, "on_track" | "at_risk" | "over">,
  { icon: string; label: string; color: string }
> = {
  on_track: { icon: "✓", label: "Meta no caminho", color: "var(--status-good)" },
  at_risk: { icon: "!", label: "Atenção: perto do limite", color: "var(--status-warning)" },
  over: { icon: "✕", label: "Meta ultrapassada", color: "var(--status-critical)" },
};

function GoalEditor({ current, onDone }: { current: number | null; onDone: () => void }) {
  const update = useUpdateSavingsGoal();
  const [value, setValue] = useState(current !== null ? String(current) : "25");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const pct = Number(value.replace(",", "."));
    if (!Number.isFinite(pct) || pct < 0 || pct > 95) {
      setError("Use um valor entre 0 e 95%.");
      return;
    }
    await update.mutateAsync(pct);
    onDone();
  }

  return (
    <form onSubmit={onSubmit} className="mt-3 space-y-2">
      <label htmlFor="goal-pct" className="block text-sm text-zinc-600">
        Quanto da renda você quer <strong>não gastar</strong> por mês?
      </label>
      <div className="flex items-center gap-2">
        <div className="relative w-28">
          <input
            id="goal-pct"
            inputMode="decimal"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            className="w-full rounded-xl border border-zinc-300 py-2 pl-3 pr-8 text-base outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100"
            autoFocus
          />
          <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400">%</span>
        </div>
        <Button type="submit" loading={update.isPending}>
          Salvar
        </Button>
        {current !== null && (
          <SecondaryButton
            type="button"
            onClick={async () => {
              await update.mutateAsync(null);
              onDone();
            }}
          >
            Remover
          </SecondaryButton>
        )}
      </div>
      {error && <p className="text-xs text-red-600">{error}</p>}
    </form>
  );
}

export function GoalCard({ data }: { data: Dashboard }) {
  const { activeWorkspace } = useAuth();
  const [editing, setEditing] = useState(false);
  const goal = data.goal;
  const canEdit = activeWorkspace?.role === "owner" || activeWorkspace?.role === "admin";
  const pct = goal.pct !== null ? Number(goal.pct) : null;

  const status = goal.status === "on_track" || goal.status === "at_risk" || goal.status === "over"
    ? STATUS[goal.status]
    : null;
  const used = goal.used_pct !== null ? Math.min(Number(goal.used_pct), 1) : 0;
  const overBy =
    goal.spending_limit !== null ? Number(data.expense) - Number(goal.spending_limit) : 0;

  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Meta de economia</h2>
          <p className="mt-0.5 text-sm text-zinc-500">
            {pct !== null ? `Poupar pelo menos ${pct.toLocaleString("pt-BR")}% da renda` : "Nenhuma meta definida"}
          </p>
        </div>
        {canEdit && !editing && (
          <button
            type="button"
            onClick={() => setEditing(true)}
            className="shrink-0 text-sm font-medium text-brand-600 hover:text-brand-700"
          >
            {pct !== null ? "Editar" : "Definir meta"}
          </button>
        )}
      </div>

      {editing && <GoalEditor current={pct} onDone={() => setEditing(false)} />}

      {!editing && status && (
        <>
          <p className="mt-4 flex items-center gap-2 text-sm font-semibold text-zinc-900">
            <span
              aria-hidden="true"
              className="flex h-5 w-5 items-center justify-center rounded-full text-xs text-white"
              style={{ backgroundColor: status.color }}
            >
              {status.icon}
            </span>
            {status.label}
          </p>
          <div
            className="mt-3 h-2.5 overflow-hidden rounded-full bg-zinc-100"
            role="progressbar"
            aria-label="Gasto em relação ao limite da meta"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(used * 100)}
          >
            <div className="h-full rounded-full transition-all" style={{ width: `${used * 100}%`, backgroundColor: status.color }} />
          </div>
          <div className="mt-1.5 flex justify-between text-xs text-zinc-500">
            <span>Gasto {formatBRL(data.expense)}</span>
            <span>Limite {formatBRL(goal.spending_limit ?? 0)}</span>
          </div>
          <p className="mt-3 text-sm text-zinc-600">
            {goal.status === "over"
              ? `Você passou ${formatBRL(overBy)} do limite. `
              : `Ainda dá para gastar ${formatBRL(goal.remaining ?? 0)} sem furar a meta. `}
            Economia no período: <strong className="text-zinc-900">{formatPercent(goal.savings_rate)}</strong>.
          </p>
          {goal.income_basis === "promised" && (
            <p className="mt-2 text-xs text-zinc-500">
              Calculado sobre o salário prometido ({formatBRL(goal.expected_income ?? 0)}), que ainda não caiu na conta.
            </p>
          )}
        </>
      )}

      {!editing && goal.status === "no_income" && (
        <p className="mt-4 text-sm text-zinc-500">
          Sem ganhos lançados neste período. Lance seus ganhos ou cadastre uma promessa de salário em Planejamento.
        </p>
      )}
      {!editing && goal.status === "no_goal" && !canEdit && (
        <p className="mt-4 text-sm text-zinc-500">Peça ao dono do grupo para definir uma meta.</p>
      )}
    </Card>
  );
}
