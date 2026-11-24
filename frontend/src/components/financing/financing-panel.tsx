"use client";

import { useState } from "react";

import { FinancingDetailView } from "@/components/financing/financing-detail";
import { FinancingForm } from "@/components/financing/financing-form";
import { FinancingImport } from "@/components/financing/financing-import";
import { Button, Card, SecondaryButton } from "@/components/ui";
import { formatBRL, formatPercent } from "@/lib/format";
import { useFinancings } from "@/lib/queries";

type View = { kind: "list" } | { kind: "import" } | { kind: "new" } | { kind: "detail"; id: string };

export function FinancingPanel() {
  const financings = useFinancings();
  const [view, setView] = useState<View>({ kind: "list" });

  if (view.kind === "import") {
    return <FinancingImport onDone={(id) => setView({ kind: "detail", id })} onCancel={() => setView({ kind: "list" })} />;
  }
  if (view.kind === "new") {
    return <FinancingForm onDone={(id) => setView({ kind: "detail", id })} onCancel={() => setView({ kind: "list" })} />;
  }
  if (view.kind === "detail") {
    return (
      <FinancingDetailView id={view.id} onBack={() => setView({ kind: "list" })} onImport={() => setView({ kind: "import" })} />
    );
  }

  const list = financings.data ?? [];
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <Button type="button" onClick={() => setView({ kind: "import" })}>
          Importar extrato (PDF)
        </Button>
        <SecondaryButton type="button" onClick={() => setView({ kind: "new" })}>
          Cadastrar manualmente
        </SecondaryButton>
      </div>

      {financings.isSuccess && list.length === 0 && (
        <Card className="text-center">
          <p className="text-3xl" aria-hidden="true">🏠</p>
          <h2 className="mt-2 text-base font-semibold">Nenhum financiamento ainda</h2>
          <p className="mx-auto mt-1 max-w-md text-sm text-zinc-500">
            Importe o extrato de evolução do saldo devedor (Sicoob ou Caixa) ou cadastre os dados do contrato. As prestações entram
            sozinhas na projeção dos próximos meses.
          </p>
        </Card>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {list.map((f) => (
          <button
            key={f.id}
            type="button"
            onClick={() => setView({ kind: "detail", id: f.id })}
            className={`rounded-2xl border border-zinc-200 bg-white p-5 text-left shadow-sm transition hover:border-brand-300 ${f.is_active ? "" : "opacity-60"}`}
          >
            <div className="flex items-baseline justify-between gap-2">
              <span className="font-semibold">{f.name}</span>
              <span className="text-xs text-zinc-500">{f.lender}</span>
            </div>
            <p className="mt-2 text-2xl font-semibold tracking-tight">{formatBRL(f.current_balance)}</p>
            <p className="text-xs text-zinc-500">saldo devedor{f.balance_estimated ? " (estimado)" : ""}</p>
            <div className="mt-3 h-1.5 rounded-full bg-zinc-100">
              <div className="h-full rounded-full bg-[var(--chart-series-1)]" style={{ width: `${Math.max(Number(f.amortized_pct) * 100, 1)}%` }} />
            </div>
            <p className="mt-2 flex flex-wrap justify-between gap-2 text-xs text-zinc-600">
              <span>
                {f.paid_installments} de {f.paid_installments + f.remaining_installments} parcelas · {formatPercent(f.amortized_pct, 1)} amortizado
              </span>
              {f.next_payment && <span>próxima: {formatBRL(f.next_payment)}</span>}
            </p>
          </button>
        ))}
      </div>
    </div>
  );
}
