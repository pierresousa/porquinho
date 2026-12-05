"use client";

import dynamic from "next/dynamic";
import { useState } from "react";

import { Card, SecondaryButton, Segmented } from "@/components/ui";
import { formatPercent } from "@/lib/format";
import { useBtcAnalysis } from "@/lib/queries";
import type { BtcAnalysis } from "@/lib/types";

// O gráfico usa canvas: carrega só no navegador.
const BtcChart = dynamic(() => import("./btc-chart").then((m) => m.BtcChart), {
  ssr: false,
  loading: () => <div className="h-80 animate-pulse rounded-xl bg-zinc-100 sm:h-96" />,
});

type Range = "1y" | "2y" | "4y" | "all";
type Currency = "usd" | "brl";

const ZONE_STYLE: Record<BtcAnalysis["zone"]["key"], { icon: string; color: string }> = {
  compra_forte: { icon: "▲", color: "var(--status-good)" },
  compra: { icon: "▲", color: "var(--status-good)" },
  neutra: { icon: "●", color: "var(--chart-axis)" },
  atencao: { icon: "!", color: "var(--status-warning)" },
  venda: { icon: "▼", color: "var(--status-critical)" },
};

const PHASES: BtcAnalysis["phase"]["key"][] = ["acumulacao", "alta", "distribuicao", "baixa"];
const PHASE_SHORT = { acumulacao: "Acumulação", alta: "Alta", distribuicao: "Distribuição", baixa: "Baixa" };

function money(value: number | null, currency: string) {
  if (value === null) return "—";
  return new Intl.NumberFormat("pt-BR", { style: "currency", currency, maximumFractionDigits: 0 }).format(value);
}

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-xl bg-zinc-50 p-3">
      <p className="text-[11px] text-zinc-500">{label}</p>
      <p className="text-base font-semibold text-zinc-900">{value}</p>
      {hint && <p className="text-[11px] text-zinc-500">{hint}</p>}
    </div>
  );
}

export function BtcAnalysisPanel() {
  const [range, setRange] = useState<Range>("4y");
  const [currency, setCurrency] = useState<Currency>("usd");
  const [logScale, setLogScale] = useState(true);
  const query = useBtcAnalysis(range, currency);
  const data = query.data;

  if (query.isPending) {
    return (
      <Card>
        <p className="text-sm text-zinc-500">
          Carregando o histórico do Bitcoin… na primeira vez o servidor baixa ~11 anos de cotações diárias.
        </p>
        <div className="mt-4 h-80 animate-pulse rounded-xl bg-zinc-100" />
      </Card>
    );
  }
  if (!data) {
    return (
      <Card>
        <p className="text-sm text-red-600">Não foi possível carregar a análise agora. Tente de novo em instantes.</p>
      </Card>
    );
  }

  const cur = data.currency;
  const zone = ZONE_STYLE[data.zone.key];
  const halvingDate = new Date(`${data.phase.last_halving}T12:00:00`).toLocaleDateString("pt-BR");
  const nextHalving = new Date(`${data.phase.next_halving_estimate}T12:00:00`).toLocaleDateString("pt-BR", {
    month: "short",
    year: "numeric",
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Segmented<Range>
          label="Período"
          value={range}
          onChange={setRange}
          options={[
            { value: "1y", label: "1A" },
            { value: "2y", label: "2A" },
            { value: "4y", label: "4A" },
            { value: "all", label: "Tudo" },
          ]}
        />
        <Segmented<Currency>
          label="Moeda"
          value={currency}
          onChange={setCurrency}
          options={[
            { value: "usd", label: "US$" },
            { value: "brl", label: "R$" },
          ]}
        />
        <label className="ml-auto flex items-center gap-2 text-xs text-zinc-600">
          <input type="checkbox" checked={logScale} onChange={(e) => setLogScale(e.target.checked)} className="accent-brand-600" />
          Escala logarítmica
        </label>
        <div className="flex w-full items-center justify-end gap-2 sm:w-auto">
          {data.updated_at && (
            <span className="text-xs text-zinc-500">
              Atualizado às {new Date(data.updated_at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}
            </span>
          )}
          <SecondaryButton type="button" onClick={() => query.refetch()} disabled={query.isFetching}>
            {query.isFetching ? "Atualizando…" : "Atualizar"}
          </SecondaryButton>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <p className="text-xs font-medium text-zinc-500">
            Bitcoin · {data.live ? "agora" : new Date(`${data.as_of}T12:00:00`).toLocaleDateString("pt-BR")}
          </p>
          <p className="mt-1 text-3xl font-semibold tracking-tight">{money(data.price, cur)}</p>
          {data.change_1d !== null && (
            <p className="mt-1 text-sm text-zinc-600">
              <span aria-hidden="true" style={{ color: data.change_1d >= 0 ? "var(--status-good)" : "var(--status-critical)" }}>
                {data.change_1d >= 0 ? "▲" : "▼"}
              </span>{" "}
              {formatPercent(Math.abs(data.change_1d), 1)} {data.change_1d >= 0 ? "de alta" : "de queda"} no dia
            </p>
          )}
        </Card>

        <Card>
          <p className="text-xs font-medium text-zinc-500">Leitura dos indicadores</p>
          <p className="mt-1 flex items-center gap-2 text-lg font-semibold">
            <span
              aria-hidden="true"
              className="flex h-6 w-6 items-center justify-center rounded-full text-xs text-white"
              style={{ backgroundColor: zone.color }}
            >
              {zone.icon}
            </span>
            {data.zone.label}
          </p>
          <ul className="mt-2 space-y-1 text-xs text-zinc-600">
            {data.zone.reasons.map((r) => (
              <li key={r}>• {r}</li>
            ))}
          </ul>
        </Card>

        <Card>
          <p className="text-xs font-medium text-zinc-500">Ciclo do Bitcoin</p>
          <p className="mt-1 text-lg font-semibold">{data.phase.label}</p>
          <ol className="mt-2 grid grid-cols-4 gap-1" aria-label="Fases do ciclo">
            {PHASES.map((p) => (
              <li
                key={p}
                className={`rounded-md px-1 py-1 text-center text-[10px] font-medium ${
                  p === data.phase.key ? "bg-brand-600 text-white" : "bg-zinc-100 text-zinc-500"
                }`}
                aria-current={p === data.phase.key ? "step" : undefined}
              >
                {PHASE_SHORT[p]}
              </li>
            ))}
          </ol>
          <p className="mt-2 text-xs text-zinc-600">{data.phase.description}</p>
          <p className="mt-1 text-[11px] text-zinc-500">
            {data.phase.months_since_halving.toLocaleString("pt-BR")} meses desde o halving de {halvingDate} · próximo
            previsto para {nextHalving} (~{data.phase.days_to_next_halving} dias)
          </p>
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 text-base font-semibold">Preço e médias móveis</h2>
        <BtcChart data={data} logScale={logScale} />
      </Card>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        <Stat label="Mayer Multiple" value={data.mayer?.toLocaleString("pt-BR") ?? "—"} hint="preço ÷ média 200d" />
        <Stat
          label="Pi Cycle"
          value={data.pi_ratio !== null ? formatPercent(data.pi_ratio, 0) : "—"}
          hint="100% = cruzamento de topo"
        />
        <Stat
          label="Queda desde a máxima"
          value={data.drawdown !== null ? formatPercent(Math.abs(data.drawdown), 1) : "—"}
          hint={`máx. ${money(data.ath, cur)}`}
        />
        <Stat label="Média 50 dias" value={money(data.sma50, cur)} />
        <Stat label="Média 200 dias" value={money(data.sma200, cur)} />
        <Stat label="Média 200 semanas" value={money(data.wma200, cur)} />
      </div>

      <p className="rounded-xl border border-zinc-200 bg-white px-4 py-3 text-[11px] leading-relaxed text-zinc-500">
        ⓘ {data.disclaimer} Fonte: {data.source}. Gráfico por TradingView Lightweight Charts™.
      </p>
    </div>
  );
}
