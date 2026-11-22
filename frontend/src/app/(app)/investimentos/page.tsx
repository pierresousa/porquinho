"use client";

import { useState } from "react";

import { BtcAnalysisPanel } from "@/components/investments/btc-analysis-panel";
import { CryptoPanel } from "@/components/investments/crypto-panel";
import { ReservePanel } from "@/components/investments/reserve-panel";
import { Card, PageHeader } from "@/components/ui";

type Tab = "reserva" | "acoes" | "cripto" | "analise";

const TABS: { id: Tab; label: string; badge?: string }[] = [
  { id: "reserva", label: "Reserva" },
  { id: "acoes", label: "Ações", badge: "Em breve" },
  { id: "cripto", label: "Cripto" },
  { id: "analise", label: "Análise BTC" },
];

export default function InvestmentsPage() {
  const [tab, setTab] = useState<Tab>("reserva");

  return (
    <>
      <PageHeader title="Investimentos" />

      <div role="tablist" aria-label="Investimentos" className="relative mb-4 flex gap-1 overflow-x-auto rounded-xl bg-zinc-100 p-1 sm:w-fit">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            type="button"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id)}
            className={`flex flex-1 shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition sm:flex-none ${
              tab === t.id ? "bg-white text-zinc-900 shadow-sm" : "text-zinc-500 hover:text-zinc-800"
            }`}
          >
            {t.label}
            {t.badge && (
              <span className="rounded-full bg-zinc-200 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-zinc-600">
                {t.badge}
              </span>
            )}
          </button>
        ))}
      </div>

      {tab === "reserva" && <ReservePanel />}

      {tab === "acoes" && (
        <Card className="text-center">
          <p className="text-3xl" aria-hidden="true">
            📈
          </p>
          <h2 className="mt-2 text-base font-semibold">Ações — em breve</h2>
          <p className="mx-auto mt-1 max-w-md text-sm text-zinc-500">
            A estrutura já está pronta no banco de dados. Em uma próxima versão você poderá registrar sua carteira de
            ações e acompanhar preço médio e rentabilidade.
          </p>
        </Card>
      )}

      {tab === "cripto" && <CryptoPanel />}
      {tab === "analise" && <BtcAnalysisPanel />}
    </>
  );
}
