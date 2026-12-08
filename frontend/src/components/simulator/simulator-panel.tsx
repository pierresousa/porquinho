"use client";

import { useState } from "react";

import { CashOrInstallments } from "@/components/simulator/cash-or-installments";
import { SimulationResult } from "@/components/simulator/simulation-result";
import { SimulatorForm } from "@/components/simulator/simulator-form";
import { Segmented } from "@/components/ui";
import type { Simulation } from "@/lib/types";

export function SimulatorPanel() {
  const [mode, setMode] = useState<"budget" | "cash">("budget");
  return (
    <div className="space-y-4">
      <div className="max-w-md">
        <Segmented label="O que simular" value={mode} onChange={setMode}
          options={[{ value: "budget", label: "Cabe no orçamento?" }, { value: "cash", label: "À vista ou parcelado?" }]} />
      </div>
      {mode === "budget" ? <BudgetSimulator /> : <CashOrInstallments />}
    </div>
  );
}

function BudgetSimulator() {
  const [result, setResult] = useState<Simulation | null>(null);
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div className="space-y-4">
        <SimulatorForm onResult={setResult} />
      </div>
      <div>
        {result ? (
          <SimulationResult result={result} />
        ) : (
          <div className="rounded-2xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500">
            Preencha a compra e toque em <strong>Simular</strong>. A projeção usa suas promessas de salário, a média de
            gastos dos últimos meses e as parcelas que você já tem.
          </div>
        )}
      </div>
    </div>
  );
}
