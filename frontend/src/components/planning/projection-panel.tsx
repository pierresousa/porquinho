"use client";

import { useState } from "react";
import { Bar, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, Field, Segmented } from "@/components/ui";
import { formatAmountInput, formatBRL, formatCompactBRL, formatMonthShort, formatPercent, parseAmount } from "@/lib/format";
import { useProjection } from "@/lib/queries";
import type { Projection, ProjectionMonth } from "@/lib/types";

const PARTS = [
  { key: "bills", name: "Contas fixas", color: "var(--chart-series-1)" },
  { key: "installments", name: "Parcelas", color: "var(--chart-series-2)" },
  { key: "financing", name: "Financiamentos", color: "var(--chart-series-3)" },
  { key: "variable", name: "Dia a dia", color: "var(--chart-series-4)" },
  { key: "envelopes", name: "Caixinhas", color: "var(--chart-series-5)" },
] as const;

type Row = { label: string; income: number; bills: number; installments: number; financing: number; variable: number; envelopes: number; net: number; m: ProjectionMonth };

function ProjectionTooltip({ active, payload }: { active?: boolean; payload?: { payload: Row }[] }) {
  if (!active || !payload?.length) return null;
  const r = payload[0].payload;
  return (
    <div className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-zinc-900">{r.label}</p>
      <p className="text-zinc-600">
        Ganhos: <span className="font-medium text-zinc-900">{formatBRL(r.income)}</span>
      </p>
      {PARTS.map((p) => (
        <p key={p.key} className="flex items-center gap-2 text-zinc-600">
          <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: p.color }} aria-hidden="true" />
          {p.name}: <span className="font-medium text-zinc-900">{formatBRL(r[p.key])}</span>
        </p>
      ))}
      <p className="mt-1 border-t border-zinc-100 pt-1 text-zinc-600">
        Sobra: <span className="font-medium text-zinc-900">{formatBRL(r.net)}</span>
      </p>
    </div>
  );
}

const MAX_MONTHS = 60;

/** Mês daqui a ``ahead`` meses, no formato do campo de mês (aaaa-mm). */
function monthInput(ahead: number): string {
  const d = new Date();
  d.setDate(1);
  d.setMonth(d.getMonth() + ahead);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

/** Quantos meses de projeção até o mês escolhido, inclusive (a projeção começa no mês que vem). */
function monthsUntil(value: string): number {
  const [y, m] = value.split("-").map(Number);
  const now = new Date();
  const diff = (y - now.getFullYear()) * 12 + (m - 1 - now.getMonth());
  return Math.min(MAX_MONTHS, Math.max(1, Number.isFinite(diff) ? diff : 12));
}

export function ProjectionPanel({ onGoTo }: { onGoTo: (tab: "contas" | "financiamentos" | "caixinhas") => void }) {
  const [horizon, setHorizon] = useState<"6" | "12" | "24" | "custom">("12");
  // Mês final escolhido (aaaa-mm). Padrão: daqui a 18 meses.
  const [until, setUntil] = useState(() => monthInput(18));
  const months = horizon === "custom" ? monthsUntil(until) : Number(horizon);
  const [variableText, setVariableText] = useState("");
  const variable = variableText.trim() ? parseAmount(variableText) : null;
  const projection = useProjection(months, variable);
  const data = projection.data;

  const rows: Row[] = (data?.months ?? []).map((m) => ({
    label: formatMonthShort(m.month),
    income: Number(m.income),
    bills: Number(m.bills),
    installments: Number(m.installments),
    financing: Number(m.financing),
    variable: Number(m.variable),
    envelopes: Number(m.envelopes ?? 0),
    net: Number(m.net),
    m,
  }));
  const usesAverage = data?.months.some((m) => m.income_source === "average");
  const noIncome = data?.months.every((m) => m.income_source === "none");
  const negatives = data?.months.filter((m) => Number(m.net) < 0) ?? [];

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold">Próximos meses</h2>
            <p className="mt-0.5 text-sm text-zinc-500">
              Ganhos esperados menos contas fixas, parcelas que você já tem, financiamentos e gastos do dia a dia.
            </p>
          </div>
          <div className="w-full sm:w-72">
            <Segmented
              label="Horizonte"
              value={horizon}
              onChange={setHorizon}
              options={[
                { value: "6", label: "6m" },
                { value: "12", label: "12m" },
                { value: "24", label: "24m" },
                { value: "custom", label: "Até…" },
              ]}
            />
            {horizon === "custom" && (
              <label className="mt-2 flex items-center justify-end gap-2 text-sm text-zinc-600">
                Até
                <input
                  type="month"
                  value={until}
                  min={monthInput(1)}
                  max={monthInput(MAX_MONTHS)}
                  onChange={(e) => e.target.value && setUntil(e.target.value)}
                  className="rounded-lg border border-zinc-300 bg-white px-2 py-1 text-sm text-zinc-900"
                />
                <span className="text-xs text-zinc-400">({months} {months === 1 ? "mês" : "meses"})</span>
              </label>
            )}
          </div>
        </div>

        {data && (
          <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <div>
              <p className="text-xs text-zinc-500">Ganhos no período</p>
              <p className="text-base font-semibold">{formatBRL(data.total_income)}</p>
            </div>
            <div>
              <p className="text-xs text-zinc-500">Despesas no período</p>
              <p className="text-base font-semibold">{formatBRL(data.total_expense)}</p>
            </div>
            <div>
              <p className="text-xs text-zinc-500">Sobra acumulada</p>
              <p className="text-base font-semibold">{formatBRL(data.total_net)}</p>
            </div>
            <div>
              <p className="text-xs text-zinc-500">Meses no vermelho</p>
              <p className="flex items-center gap-1.5 text-base font-semibold">
                {negatives.length === 0 ? (
                  <>
                    <span aria-hidden="true" style={{ color: "var(--status-good)" }}>●</span> nenhum
                  </>
                ) : (
                  <>
                    <span aria-hidden="true" style={{ color: "var(--status-critical)" }}>▲</span> {negatives.length}
                    <span className="text-xs font-normal text-zinc-500">a partir de {formatMonthShort(negatives[0].month)}</span>
                  </>
                )}
              </p>
            </div>
          </div>
        )}

        {noIncome && (
          <p className="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-800">
            ⚠ Cadastre sua renda em <button type="button" className="font-semibold underline" onClick={() => onGoTo("contas")}>Contas fixas e renda</button> para a projeção ter ganhos.
          </p>
        )}
        {usesAverage && !noIncome && (
          <p className="mt-3 text-xs text-zinc-500">
            Sem promessa de salário em alguns meses: usei a média de ganhos dos últimos meses ({formatBRL(data?.baseline.average_income ?? 0)}).
          </p>
        )}
      </Card>

      {data && rows.length > 0 && (
        <Card>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-zinc-600" aria-label="Legenda">
            <li className="flex items-center gap-1.5">
              <span className="h-0.5 w-4 bg-[var(--chart-ink)]" aria-hidden="true" />
              Ganhos
            </li>
            {PARTS.map((p) => (
              <li key={p.key} className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: p.color }} aria-hidden="true" />
                {p.name}
              </li>
            ))}
          </ul>
          <div className="mt-3 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={rows} barCategoryGap="22%" margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
                <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fill: "var(--chart-axis)", fontSize: 11 }} interval="preserveStartEnd" minTickGap={8} />
                <YAxis tickLine={false} axisLine={false} width={56} tick={{ fill: "var(--chart-axis)", fontSize: 11 }} tickFormatter={(v: number) => formatCompactBRL(v)} />
                <Tooltip content={<ProjectionTooltip />} cursor={{ fill: "rgba(120,113,108,0.08)" }} />
                {PARTS.map((p, i) => (
                  <Bar
                    key={p.key}
                    dataKey={p.key}
                    stackId="expense"
                    fill={p.color}
                    stroke="#fff"
                    strokeWidth={1}
                    maxBarSize={28}
                    radius={i === PARTS.length - 1 ? [4, 4, 0, 0] : 0}
                  />
                ))}
                <Line type="monotone" dataKey="income" stroke="var(--chart-ink)" strokeWidth={2} dot={{ r: 3 }} activeDot={{ r: 5 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>

          <details className="mt-3 text-sm" open>
            <summary className="cursor-pointer text-xs font-medium text-zinc-500">Tabela mês a mês</summary>
            <div className="relative mt-2 overflow-x-auto">
              <table className="w-full whitespace-nowrap text-xs">
                <thead className="text-left text-zinc-500">
                  <tr>
                    <th className="py-1 pr-3 font-medium">Mês</th>
                    <th className="py-1 pr-3 text-right font-medium">Ganhos</th>
                    {PARTS.map((p) => (
                      <th key={p.key} className="py-1 pr-3 text-right font-medium">{p.name}</th>
                    ))}
                    <th className="py-1 pr-3 text-right font-medium">Sobra</th>
                    <th className="py-1 text-right font-medium">Acumulado</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-100">
                  {rows.map((r) => (
                    <tr key={r.m.month}>
                      <td className="py-1 pr-3">{r.label}</td>
                      <td className="py-1 pr-3 text-right">{formatBRL(r.income)}</td>
                      {PARTS.map((p) => (
                        <td key={p.key} className="py-1 pr-3 text-right">{r[p.key] ? formatBRL(r[p.key]) : "—"}</td>
                      ))}
                      <td className={`py-1 pr-3 text-right font-medium ${r.net < 0 ? "text-red-700" : ""}`}>
                        {r.net < 0 && <span aria-hidden="true">▲ </span>}
                        {formatBRL(r.net)}
                      </td>
                      <td className="py-1 text-right">{formatBRL(r.m.cumulative)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </Card>
      )}

      {data && (
        <Card>
          <h2 className="text-base font-semibold">Como calculei</h2>
          <ul className="mt-2 space-y-1.5 text-sm text-zinc-600">
            <li>
              <strong className="text-zinc-800">Contas fixas</strong>: {formatBRL(data.baseline.bills_monthly)}/mês —{" "}
              <button type="button" className="font-medium text-brand-600" onClick={() => onGoTo("contas")}>editar</button>
            </li>
            <li>
              <strong className="text-zinc-800">Financiamentos</strong>: {formatBRL(data.baseline.financing_monthly)} no próximo mês —{" "}
              <button type="button" className="font-medium text-brand-600" onClick={() => onGoTo("financiamentos")}>ver</button>
            </li>
            {Number(data.baseline.envelopes_monthly ?? 0) > 0 && (
              <li>
                <strong className="text-zinc-800">Caixinhas</strong>: {formatBRL(data.baseline.envelopes_monthly ?? 0)}/mês para guardar —{" "}
                <button type="button" className="font-medium text-brand-600" onClick={() => onGoTo("caixinhas")}>ver</button>
              </li>
            )}
            <li>
              <strong className="text-zinc-800">Parcelas</strong>: compras parceladas que aparecem nos seus extratos (ex.: 3/10 → mais 7 meses).
            </li>
            <li>
              <strong className="text-zinc-800">Dia a dia</strong>:{" "}
              {data.baseline.variable_source === "auto" && data.baseline.months_used === 0 ? (
                <>ainda não há meses completos com gastos para calcular a média — informe um valor abaixo.</>
              ) : data.baseline.variable_source === "auto" ? (
                <>
                  o que você gastou em média nos últimos {data.baseline.months_used} mês(es), tirando o que já entra à
                  parte na projeção = <strong>{formatBRL(data.baseline.variable_estimate)}</strong>/mês.
                </>
              ) : (
                <>valor que você informou: <strong>{formatBRL(data.baseline.variable_estimate)}</strong>/mês.</>
              )}
            </li>
          </ul>
          {data.baseline.variable_source === "auto" && data.baseline.day_to_day && (
            <DayToDayBreakdown d={data.baseline.day_to_day} months={data.baseline.months_used} />
          )}
          <div className="mt-3 max-w-xs">
            <Field
              id="proj-variable"
              label="Gastos do dia a dia por mês (opcional)"
              hint="Deixe vazio para usar a estimativa automática."
              inputMode="decimal"
              placeholder={formatAmountInput(Number(data.baseline.variable_estimate))}
              value={variableText}
              onChange={(e) => setVariableText(e.target.value)}
            />
          </div>
          {data.baseline.goal_pct && (
            <p className="mt-3 text-xs text-zinc-500">
              Meta de economia: {formatPercent(Number(data.baseline.goal_pct) / 100)} da renda. Meses que cumprem:{" "}
              {data.months.filter((m) => m.meets_goal).length} de {data.months.length}.
            </p>
          )}
        </Card>
      )}
    </div>
  );
}

function DayToDayBreakdown({
  d,
  months,
}: {
  d: NonNullable<Projection["baseline"]["day_to_day"]>;
  months: number;
}) {
  const rows: [string, string, string][] = [
    ["Parcelas de compras", d.installments, "média das parcelas (x/y) nos extratos"],
    ["Contas fixas", d.bills, "valor cadastrado para o próximo mês"],
    ["Financiamentos", d.financing, "prestação do próximo mês"],
  ];
  return (
    <div className="mt-3 rounded-xl bg-zinc-50 p-3 text-sm">
      <p className="text-xs font-medium text-zinc-500">Média mensal dos últimos {months} mês(es)</p>
      <dl className="mt-2 space-y-1.5">
        <div className="flex justify-between gap-3">
          <dt className="text-zinc-700">Todas as despesas</dt>
          <dd className="tabular-nums">{formatBRL(d.total)}</dd>
        </div>
        {rows.map(([label, value, detail]) => (
          <div key={label} className="flex justify-between gap-3">
            <dt className="min-w-0 text-zinc-600">
              − {label}
              <span className="block truncate text-xs text-zinc-400">{detail}</span>
            </dt>
            <dd className="shrink-0 tabular-nums text-zinc-600">{formatBRL(Number(value) ? -Number(value) : 0)}</dd>
          </div>
        ))}
        <div className="flex justify-between gap-3 border-t border-zinc-200 pt-1.5 font-semibold text-zinc-900">
          <dt>= Dia a dia</dt>
          <dd className="tabular-nums">{formatBRL(d.day_to_day)}</dd>
        </div>
      </dl>
      <p className="mt-2 text-xs text-zinc-500">
        Pagamento de fatura, transferências entre suas contas e aportes na reserva não contam como gasto.
      </p>
    </div>
  );
}
