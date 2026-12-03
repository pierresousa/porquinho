"use client";

import { useEffect, useState } from "react";
import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, Field } from "@/components/ui";
import { formatAmountInput, formatBRL, formatCompactBRL, parseAmount } from "@/lib/format";
import { simulate } from "@/lib/independence";
import { useReserve, useWealth } from "@/lib/queries";
import { HelpLink } from "@/components/help/help-link";

function pct(text: string): number {
  const v = parseAmount(text);
  return v === null ? 0 : v / 100;
}

function duration(months: number): string {
  const y = Math.floor(months / 12);
  const m = months % 12;
  if (y === 0) return `${m} ${m === 1 ? "mês" : "meses"}`;
  return m === 0 ? `${y} ${y === 1 ? "ano" : "anos"}` : `${y} ${y === 1 ? "ano" : "anos"} e ${m} ${m === 1 ? "mês" : "meses"}`;
}

/** Quanto investir por mês para viver de renda, e em quantos anos. */
export function IndependencePanel() {
  const reserve = useReserve();
  const wealth = useWealth();
  const [cost, setCost] = useState("");
  const [invested, setInvested] = useState("");
  const [contribution, setContribution] = useState("1.000,00");
  const [realReturn, setRealReturn] = useState("4");
  const [withdrawal, setWithdrawal] = useState("4");
  const [years, setYears] = useState("20");
  const [touched, setTouched] = useState({ cost: false, invested: false });

  // Sugestões a partir dos seus dados (dá para mudar à vontade).
  useEffect(() => {
    if (!touched.cost && reserve.data && Number(reserve.data.monthly_expense) > 0) {
      setCost(formatAmountInput(Math.round(Number(reserve.data.monthly_expense))));
    }
  }, [reserve.data, touched.cost]);
  useEffect(() => {
    if (!touched.invested && wealth.data) {
      const total = wealth.data.parts
        .filter((p) => p.key === "reserve" || p.key === "stocks" || p.key === "crypto")
        .reduce((s, p) => s + Number(p.value), 0);
      setInvested(formatAmountInput(Math.round(total)));
    }
  }, [wealth.data, touched.invested]);

  const input = {
    monthlyCost: parseAmount(cost) ?? 0,
    invested: parseAmount(invested) ?? 0,
    monthlyContribution: parseAmount(contribution) ?? 0,
    realReturn: pct(realReturn),
    withdrawalRate: pct(withdrawal),
    targetYears: Math.max(1, Math.min(60, Number(years) || 0)),
  };
  const result = simulate(input);
  const ready = input.monthlyCost > 0 && input.withdrawalRate > 0;
  const thisYear = new Date().getFullYear();

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,22rem)_1fr]">
      <Card>
        <h2 className="text-base font-semibold">Seus números</h2>
        <p className="mt-0.5 text-sm text-zinc-500">
          Tudo em valores de hoje: os juros são os reais, já descontada a inflação.
        </p>
        <div className="mt-1"><HelpLink topic="independencia" label="Juros reais e retirada" /></div>
        <div className="mt-4 space-y-3">
          <Field id="fi-cost" label="Custo de vida por mês (R$)" inputMode="decimal" value={cost}
            hint={reserve.data && Number(reserve.data.monthly_expense) > 0 ? "Sugerido: sua média de gastos dos últimos meses." : undefined}
            onChange={(e) => { setCost(e.target.value); setTouched((t) => ({ ...t, cost: true })); }} />
          <Field id="fi-invested" label="Já investido (R$)" inputMode="decimal" value={invested}
            hint="Sugerido: reserva + ações + cripto."
            onChange={(e) => { setInvested(e.target.value); setTouched((t) => ({ ...t, invested: true })); }} />
          <Field id="fi-contribution" label="Investe por mês (R$)" inputMode="decimal" value={contribution}
            onChange={(e) => setContribution(e.target.value)} />
          <div className="grid grid-cols-3 gap-2">
            <Field id="fi-return" label="Juros reais (% a.a.)" inputMode="decimal" value={realReturn}
              onChange={(e) => setRealReturn(e.target.value)} />
            <Field id="fi-withdraw" label="Retirada (% a.a.)" inputMode="decimal" value={withdrawal}
              onChange={(e) => setWithdrawal(e.target.value)} />
            <Field id="fi-years" label="Prazo (anos)" inputMode="numeric" value={years}
              onChange={(e) => setYears(e.target.value.replace(/\D/g, "").slice(0, 2))} />
          </div>
          <p className="text-xs text-zinc-500">
            Retirada de 4% ao ano é a regra mais usada: o patrimônio precisa ser 25 vezes o custo anual. Quanto
            menor a retirada, mais seguro e maior o alvo.
          </p>
        </div>
      </Card>

      <div className="space-y-4">
        {!ready ? (
          <Card><p className="text-sm text-zinc-600">Informe o custo de vida e a taxa de retirada para simular.</p></Card>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-3">
              <Card>
                <p className="text-sm text-zinc-500">Patrimônio para viver de renda</p>
                <p className="mt-1 text-2xl font-semibold tabular-nums">{formatBRL(result.target)}</p>
                <p className="mt-1 text-xs text-zinc-500">Você já tem {Math.round(result.progress * 100)}%.</p>
              </Card>
              <Card>
                <p className="text-sm text-zinc-500">Com {formatBRL(input.monthlyContribution)} por mês</p>
                <p className="mt-1 text-2xl font-semibold">
                  {result.monthsToTarget === null ? "Não chega" : result.monthsToTarget === 0 ? "Já chegou" : duration(result.monthsToTarget)}
                </p>
                <p className="mt-1 text-xs text-zinc-500">
                  {result.monthsToTarget === null
                    ? "Aumente o aporte ou os juros."
                    : result.monthsToTarget > 0 && `Por volta de ${thisYear + Math.ceil(result.monthsToTarget / 12)}.`}
                </p>
              </Card>
              <Card>
                <p className="text-sm text-zinc-500">Para chegar em {input.targetYears} anos</p>
                <p className="mt-1 text-2xl font-semibold tabular-nums">{formatBRL(result.contributionForTarget)}</p>
                <p className="mt-1 text-xs text-zinc-500">por mês</p>
              </Card>
            </div>

            <Card>
              <h2 className="text-base font-semibold">Patrimônio ao longo dos anos</h2>
              <p className="mt-0.5 text-sm text-zinc-500">
                Hoje ele já pagaria {formatBRL(result.passiveIncomeToday)} por mês.
              </p>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={result.path} margin={{ top: 16, right: 8, bottom: 0, left: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--chart-grid, #e4e4e7)" />
                    <XAxis dataKey="year" tickFormatter={(y) => String(thisYear + y)} tickLine={false} axisLine={false}
                      tick={{ fontSize: 12, fill: "#71717a" }} minTickGap={24} />
                    <YAxis tickFormatter={(v) => formatCompactBRL(v)} tickLine={false} axisLine={false} width={64}
                      tick={{ fontSize: 12, fill: "#71717a" }} />
                    <Tooltip
                      formatter={(v) => [formatBRL(Number(v)), "Patrimônio"]}
                      labelFormatter={(y) => `${thisYear + Number(y)}`}
                    />
                    <ReferenceLine y={result.target} stroke="var(--status-good, #15803d)" strokeDasharray="4 4"
                      label={{ value: "Independência", position: "insideTopLeft", fontSize: 12, fill: "#15803d" }} />
                    <Area type="monotone" dataKey="value" stroke="var(--chart-series-1)" strokeWidth={2}
                      fill="var(--chart-series-1)" fillOpacity={0.12} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <p className="text-xs text-zinc-500">
              Simulação com juros constantes. Na vida real o rendimento varia de ano para ano; refaça a conta de
              tempos em tempos. Não é recomendação de investimento.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
