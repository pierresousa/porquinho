"use client";

import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Sheet } from "@/components/sheet";
import { Button, Card, SecondaryButton, Segmented } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatBRL, formatCompactBRL, formatMonthShort, formatShortDate } from "@/lib/format";
import { useConvertToInvestment, useInvestmentFlowCandidates, useInvestmentFlows } from "@/lib/queries";

const SERIES = [
  { key: "applied", name: "Aplicado", color: "var(--chart-series-1)" },
  { key: "redeemed", name: "Resgatado", color: "var(--chart-series-3)" },
] as const;

type Point = { label: string; applied: number; redeemed: number; net: number };

function FlowTooltip({ active, payload }: { active?: boolean; payload?: { payload: Point }[] }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-zinc-900">{p.label}</p>
      {SERIES.map((s) => (
        <p key={s.key} className="flex items-center gap-2 text-zinc-600">
          <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: s.color }} aria-hidden="true" />
          {s.name}: <span className="font-medium text-zinc-900">{formatBRL(p[s.key])}</span>
        </p>
      ))}
      <p className="mt-1 border-t border-zinc-100 pt-1 text-zinc-600">
        Líquido: <span className="font-medium text-zinc-900">{formatBRL(p.net)}</span>
      </p>
    </div>
  );
}

const KIND_NOW: Record<string, string> = { transfer: "transferência", expense: "despesa", income: "ganho" };

/** Lançamentos antigos que parecem aplicação/resgate: a pessoa confere e converte de uma vez. */
function ConvertSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const candidates = useInvestmentFlowCandidates(open);
  const convert = useConvertToInvestment();
  const [skipped, setSkipped] = useState<Set<string>>(new Set());
  const items = candidates.data ?? [];
  const chosen = items.filter((c) => !skipped.has(c.id));

  function toggle(id: string) {
    setSkipped((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <Sheet open={open} onClose={onClose} title="Converter para Investimento">
      <p className="text-sm text-zinc-600">
        Estes lançamentos parecem aplicação ou resgate, mas estão como transferência, despesa ou ganho. Convertidos, saem
        dos ganhos e despesas do mês (o dinheiro continua seu, só mudou de lugar). Desmarque o que não for investimento.
      </p>
      {candidates.isPending ? (
        <div className="mt-3 h-24 animate-pulse rounded-xl bg-zinc-100" />
      ) : items.length === 0 ? (
        <p className="mt-3 text-sm text-zinc-500">Nada para converter.</p>
      ) : (
        <>
          <ul className="mt-3 divide-y divide-zinc-100">
            {items.map((c) => (
              <li key={c.id}>
                <label className="flex cursor-pointer items-start gap-3 py-2.5 text-sm">
                  <input type="checkbox" className="mt-1 accent-brand-600" checked={!skipped.has(c.id)}
                    onChange={() => toggle(c.id)} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium text-zinc-900">{c.description}</span>
                    <span className="block text-xs text-zinc-500">
                      {formatShortDate(c.date)} · {c.account.name} · hoje é {KIND_NOW[c.kind]} → vira{" "}
                      {c.action === "application" ? "aplicação" : "resgate"}
                    </span>
                  </span>
                  <span className="shrink-0 tabular-nums">{formatBRL(c.amount)}</span>
                </label>
              </li>
            ))}
          </ul>
          {convert.isError && (
            <p className="mt-2 text-sm text-red-600">
              {convert.error instanceof ApiError ? convert.error.message : "Não foi possível converter."}
            </p>
          )}
          <div className="mt-3 flex gap-2">
            <Button
              loading={convert.isPending}
              disabled={chosen.length === 0}
              onClick={() => convert.mutate(chosen.map((c) => c.id), { onSuccess: onClose })}
            >
              Converter {chosen.length} lançamento{chosen.length === 1 ? "" : "s"}
            </Button>
            <SecondaryButton onClick={onClose}>Agora não</SecondaryButton>
          </div>
        </>
      )}
    </Sheet>
  );
}

/** Quanto foi para os investimentos e quanto voltou, mês a mês (lançamentos do tipo Investimento). */
export function InvestmentFlowsCard() {
  const [months, setMonths] = useState<"6" | "12" | "24">("12");
  const [converting, setConverting] = useState(false);
  const { data, isPending } = useInvestmentFlows(Number(months));

  const points: Point[] = (data?.months ?? []).map((m) => ({
    label: formatMonthShort(m.month),
    applied: Number(m.applied) + Number(m.rebalanced_out),
    redeemed: Number(m.redeemed) + Number(m.rebalanced_in),
    net: Number(m.net),
  }));
  const empty = points.every((p) => p.applied === 0 && p.redeemed === 0);

  return (
    <Card className="lg:col-span-2">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Aplicações e resgates</h2>
          <p className="mt-0.5 text-sm text-zinc-500">
            Quanto saiu das suas contas para investir e quanto voltou, pelos lançamentos do tipo Investimento.
          </p>
        </div>
        <div className="w-full sm:w-48">
          <Segmented label="Período" value={months} onChange={setMonths}
            options={[{ value: "6", label: "6m" }, { value: "12", label: "12m" }, { value: "24", label: "24m" }]} />
        </div>
      </div>

      {data && data.candidates > 0 && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-amber-50 px-3.5 py-2.5 text-sm text-amber-900">
          <span>
            {data.candidates} lançamento{data.candidates === 1 ? "" : "s"} antigo{data.candidates === 1 ? "" : "s"} parece
            {data.candidates === 1 ? "" : "m"} aplicação ou resgate, mas não {data.candidates === 1 ? "está" : "estão"} como
            Investimento.
          </span>
          <button type="button" className="font-medium underline" onClick={() => setConverting(true)}>Conferir e converter</button>
        </div>
      )}

      {isPending || !data ? (
        <div className="mt-4 h-56 animate-pulse rounded-xl bg-zinc-100" />
      ) : (
        <>
          <dl className="mt-4 grid grid-cols-3 gap-3 text-sm">
            <div>
              <dt className="text-xs text-zinc-500">Aplicado</dt>
              <dd className="font-semibold tabular-nums">{formatBRL(data.applied)}</dd>
            </div>
            <div>
              <dt className="text-xs text-zinc-500">Resgatado</dt>
              <dd className="font-semibold tabular-nums">{formatBRL(data.redeemed)}</dd>
            </div>
            <div>
              <dt className="text-xs text-zinc-500">Líquido investido</dt>
              <dd className="font-semibold tabular-nums">{formatBRL(data.net)}</dd>
            </div>
          </dl>
          {empty ? (
            <p className="py-8 text-center text-sm text-zinc-500">
              Nenhuma aplicação ou resgate no período. Marque lançamentos como Investimento (Outro → Investimento) ou
              importe o extrato: “Aplicação”, “Resgate”, CDB e Tesouro já entram assim.
            </p>
          ) : (
            <>
              <ul className="mt-4 flex gap-3 text-xs text-zinc-600" aria-label="Legenda">
                {SERIES.map((s) => (
                  <li key={s.key} className="flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: s.color }} aria-hidden="true" />
                    {s.name}
                  </li>
                ))}
              </ul>
              <div className="mt-2 h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={points} barGap={2} barCategoryGap="28%" margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={12} />
                    <YAxis tickFormatter={(v) => formatCompactBRL(Number(v))} tickLine={false} axisLine={false}
                      fontSize={12} width={64} />
                    <Tooltip content={<FlowTooltip />} cursor={{ fill: "var(--chart-grid)", opacity: 0.4 }} />
                    {SERIES.map((s) => (
                      <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} radius={[4, 4, 0, 0]} maxBarSize={22} />
                    ))}
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <p className="mt-2 text-xs text-zinc-500">
                Rebalanceamentos entram junto: saída como aplicado, entrada como resgatado.
              </p>
            </>
          )}
        </>
      )}
      <ConvertSheet open={converting} onClose={() => setConverting(false)} />
    </Card>
  );
}
