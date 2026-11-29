"use client";

import { useState } from "react";

import { BtcAnalysisPanel } from "@/components/investments/btc-analysis-panel";
import { CryptoPanel } from "@/components/investments/crypto-panel";
import { ReservePanel } from "@/components/investments/reserve-panel";
import { StocksPanel } from "@/components/investments/stocks-panel";
import { TaxPanel } from "@/components/investments/tax-panel";
import { WealthPanel } from "@/components/investments/wealth-panel";
import { PageHeader } from "@/components/ui";

type Tab = "patrimonio" | "reserva" | "acoes" | "cripto" | "analise" | "ir";

const TABS: { id: Tab; label: string; badge?: string }[] = [
  { id: "patrimonio", label: "Patrimônio" },
  { id: "reserva", label: "Reserva" },
  { id: "acoes", label: "Ações" },
  { id: "cripto", label: "Cripto" },
  { id: "analise", label: "Análise BTC" },
  { id: "ir", label: "Imposto de Renda" },
];

export default function InvestmentsPage() {
  const [tab, setTab] = useState<Tab>("patrimonio");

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

      {tab === "patrimonio" && <WealthPanel />}
      {tab === "reserva" && <ReservePanel />}

      {tab === "acoes" && <StocksPanel />}

      {tab === "cripto" && <CryptoPanel />}
      {tab === "analise" && <BtcAnalysisPanel />}
      {tab === "ir" && <TaxPanel />}
    </>
  );
}
