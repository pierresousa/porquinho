import { formatBRL } from "@/lib/format";
import type { CategoryBudget } from "@/lib/types";

const TONE = {
  ok: { bar: "bg-emerald-500", text: "text-zinc-500" },
  warning: { bar: "bg-amber-500", text: "text-amber-700" },
  over: { bar: "bg-rose-500", text: "text-rose-700" },
};

/** Barra de um orçamento: quanto do limite já foi usado e, no mês corrente, o ritmo. */
export function BudgetBar({ budget, compact = false }: { budget: CategoryBudget; compact?: boolean }) {
  const pct = Math.min(Number(budget.pct), 1);
  const tone = TONE[budget.status];
  const remaining = Number(budget.remaining);
  const projectedOver = budget.projected !== null && Number(budget.projected) > Number(budget.amount);
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="min-w-0 truncate font-medium text-zinc-800">
          {budget.category?.icon ? `${budget.category.icon} ` : ""}
          {budget.category?.name}
        </span>
        <span className="shrink-0 tabular-nums text-zinc-700">
          {formatBRL(budget.spent)} <span className="text-zinc-400">de {formatBRL(budget.amount)}</span>
        </span>
      </div>
      <div
        className="mt-1.5 h-2 overflow-hidden rounded-full bg-zinc-100"
        role="progressbar"
        aria-label={`${budget.category?.name}: ${Math.round(Number(budget.pct) * 100)}% do orçamento`}
        aria-valuenow={Math.round(Number(budget.pct) * 100)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className={`h-full rounded-full ${tone.bar}`} style={{ width: `${Math.max(pct * 100, 2)}%` }} />
      </div>
      {!compact && (
        <p className={`mt-1 text-xs ${tone.text}`}>
          {budget.status === "over"
            ? `Passou ${formatBRL(-remaining)} do limite.`
            : `Faltam ${formatBRL(remaining)}.`}
          {projectedOver && budget.status !== "over" && ` No ritmo atual, fecha em ${formatBRL(budget.projected!)}.`}
        </p>
      )}
    </div>
  );
}
