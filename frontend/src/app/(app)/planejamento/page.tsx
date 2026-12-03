"use client";

import { useEffect, useState } from "react";

import { FinancingPanel } from "@/components/financing/financing-panel";
import { GoalsPanel } from "@/components/goals/goals-panel";
import { BudgetsPanel } from "@/components/insights/budgets-panel";
import { BillSuggestionsCard } from "@/components/planning/bill-suggestions-card";
import { BillsCard } from "@/components/planning/bills-card";
import { EnvelopesPanel } from "@/components/planning/envelopes-panel";
import { IndependencePanel } from "@/components/planning/independence-panel";
import { ProjectionPanel } from "@/components/planning/projection-panel";
import { PromisesCard } from "@/components/simulator/promises-card";
import { SimulatorPanel } from "@/components/simulator/simulator-panel";
import { PageHeader } from "@/components/ui";

type Tab = "projecao" | "objetivos" | "caixinhas" | "orcamentos" | "contas" | "financiamentos" | "simulador" | "independencia";

const TABS: { id: Tab; label: string }[] = [
  { id: "projecao", label: "Projeção" },
  { id: "objetivos", label: "Objetivos" },
  { id: "caixinhas", label: "Caixinhas" },
  { id: "orcamentos", label: "Orçamentos" },
  { id: "contas", label: "Contas fixas e renda" },
  { id: "financiamentos", label: "Financiamentos" },
  { id: "simulador", label: "Simular compra" },
  { id: "independencia", label: "Independência" },
];

export default function PlanningPage() {
  const [tab, setTab] = useState<Tab>("projecao");

  // Permite links diretos: /planejamento?aba=simulador
  useEffect(() => {
    const wanted = new URLSearchParams(window.location.search).get("aba");
    if (wanted && TABS.some((t) => t.id === wanted)) setTab(wanted as Tab);
  }, []);

  function go(next: Tab) {
    setTab(next);
    window.history.replaceState(null, "", next === "projecao" ? "/planejamento" : `/planejamento?aba=${next}`);
  }

  return (
    <>
      <PageHeader title="Planejamento" subtitle="O que vem pela frente: objetivos, limites, contas, parcelas e financiamentos." />

      <div role="tablist" aria-label="Planejamento" className="relative mb-4 flex gap-1 overflow-x-auto rounded-xl bg-zinc-100 p-1 sm:w-fit">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            type="button"
            aria-selected={tab === t.id}
            onClick={() => go(t.id)}
            className={`shrink-0 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition ${
              tab === t.id ? "bg-white text-zinc-900 shadow-sm" : "text-zinc-500 hover:text-zinc-800"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "projecao" && <ProjectionPanel onGoTo={go} />}
      {tab === "objetivos" && <GoalsPanel />}
      {tab === "orcamentos" && <BudgetsPanel />}
      {tab === "contas" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <BillSuggestionsCard />
          <BillsCard />
          <PromisesCard />
        </div>
      )}
      {tab === "financiamentos" && <FinancingPanel />}
      {tab === "simulador" && <SimulatorPanel />}
      {tab === "independencia" && <IndependencePanel />}
      {tab === "caixinhas" && <EnvelopesPanel />}
    </>
  );
}
