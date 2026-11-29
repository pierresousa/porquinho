"use client";

import { useState } from "react";

import { Card } from "@/components/ui";
import { formatBRL, formatMonthShort, formatShortDate } from "@/lib/format";
import { useTaxReport } from "@/lib/queries";

const INCOME_LABEL = { dividendo: "Dividendos (isentos)", rendimento: "Rendimentos de FII (isentos)", jcp: "JCP (tributação exclusiva)" };

export function TaxPanel() {
  const thisYear = new Date().getFullYear();
  const [year, setYear] = useState(thisYear - 1);
  const { data, isLoading } = useTaxReport(year);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-2xl text-sm text-zinc-600">
          Rascunho da declaração do ano-calendário com o que o Porquinho já sabe. Confira sempre com os informes de
          rendimentos do banco e da corretora.
        </p>
        <label className="flex items-center gap-2 text-sm text-zinc-700">
          Ano
          <select value={year} onChange={(e) => setYear(Number(e.target.value))}
            className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-sm">
            {[0, 1, 2, 3].map((d) => <option key={d} value={thisYear - d}>{thisYear - d}</option>)}
          </select>
        </label>
      </div>

      {isLoading || !data ? (
        <div className="h-48 animate-pulse rounded-2xl bg-zinc-100" />
      ) : (
        <>
          <Card>
            <h2 className="text-base font-semibold">Bens e direitos</h2>
            {data.assets.length === 0 ? (
              <p className="mt-2 text-sm text-zinc-500">Nenhum investimento registrado nesses anos.</p>
            ) : (
              <div className="relative mt-3 overflow-x-auto">
                <table className="w-full min-w-[640px] text-sm">
                  <thead className="text-left text-xs text-zinc-500">
                    <tr>
                      <th className="py-2 pr-3 font-medium">Grupo / código</th>
                      <th className="py-2 pr-3 font-medium">Bem</th>
                      <th className="py-2 pr-3 text-right font-medium">31/12/{year - 1}</th>
                      <th className="py-2 text-right font-medium">31/12/{year}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100 align-top">
                    {data.assets.map((a) => (
                      <tr key={`${a.group}-${a.name}`}>
                        <td className="py-2.5 pr-3 text-xs text-zinc-600">
                          {a.group}{a.code ? ` · código ${a.code}` : ""}
                        </td>
                        <td className="py-2.5 pr-3">
                          <span className="font-medium">{a.name}</span>
                          <span className="block text-xs text-zinc-500">{a.discrimination}</span>
                        </td>
                        <td className="py-2.5 pr-3 text-right tabular-nums">{formatBRL(a.previous)}</td>
                        <td className="py-2.5 text-right tabular-nums font-medium">{formatBRL(a.current)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <h2 className="text-base font-semibold">Proventos de {year}</h2>
              {data.incomes.length === 0 ? (
                <p className="mt-2 text-sm text-zinc-500">Nenhum provento lançado no ano.</p>
              ) : (
                <>
                  <ul className="mt-3 space-y-1.5 text-sm">
                    {Object.entries(data.incomes_total).map(([kind, total]) => (
                      <li key={kind} className="flex justify-between gap-3 font-medium">
                        <span>{INCOME_LABEL[kind as keyof typeof INCOME_LABEL] ?? kind}</span>
                        <span className="tabular-nums">{formatBRL(total)}</span>
                      </li>
                    ))}
                  </ul>
                  <details className="mt-3 text-sm">
                    <summary className="cursor-pointer text-xs font-medium text-zinc-500">Por ativo</summary>
                    <ul className="mt-2 space-y-1">
                      {data.incomes.map((i) => (
                        <li key={`${i.kind}-${i.ticker}`} className="flex justify-between gap-3 text-zinc-600">
                          <span>{i.ticker} · {i.kind}</span>
                          <span className="tabular-nums">{formatBRL(i.amount)}</span>
                        </li>
                      ))}
                    </ul>
                  </details>
                </>
              )}
            </Card>

            <Card>
              <h2 className="text-base font-semibold">Dívidas e ônus reais</h2>
              {data.debts.length === 0 ? (
                <p className="mt-2 text-sm text-zinc-500">Nenhum financiamento no período.</p>
              ) : (
                <ul className="mt-3 space-y-3 text-sm">
                  {data.debts.map((d) => (
                    <li key={d.name}>
                      <p className="font-medium">{d.name}{d.lender ? ` · ${d.lender}` : ""}</p>
                      <p className="text-xs text-zinc-600">
                        31/12/{year - 1}: {formatBRL(d.previous)} · 31/12/{year}: {formatBRL(d.current)} · pago no ano:{" "}
                        {formatBRL(d.paid_in_year)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          <Card>
            <h2 className="text-base font-semibold">Renda variável mês a mês</h2>
            <p className="mt-0.5 text-sm text-zinc-500">
              Lucro isento em vendas de ações até R$ 20 mil/mês: {formatBRL(data.exempt_profit_total)} · DARF no ano:{" "}
              {formatBRL(data.darf_total)}
            </p>
            {data.stock_months.length > 0 && (
              <div className="relative mt-3 overflow-x-auto">
                <table className="w-full min-w-[480px] text-sm">
                  <thead className="text-left text-xs text-zinc-500">
                    <tr>
                      <th className="py-2 pr-3 font-medium">Mês</th>
                      <th className="py-2 pr-3 text-right font-medium">Vendas de ações</th>
                      <th className="py-2 pr-3 text-right font-medium">Resultado</th>
                      <th className="py-2 text-right font-medium">DARF</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {data.stock_months.map((m) => (
                      <tr key={m.month}>
                        <td className="py-2 pr-3">{formatMonthShort(m.month)}{m.exempt ? " · isento" : ""}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{formatBRL(m.sales_acoes)}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{formatBRL(m.result)}</td>
                        <td className="py-2 text-right tabular-nums">
                          {Number(m.darf) > 0 ? `${formatBRL(m.darf)}${m.due_date ? ` (até ${formatShortDate(m.due_date)})` : ""}` : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card>
            <h2 className="text-base font-semibold">Cripto mês a mês</h2>
            <p className="mt-0.5 text-sm text-zinc-500">
              Ganho isento quando o total vendido no mês fica até R$ 35 mil · DARF (código 4600) no ano:{" "}
              {formatBRL(data.crypto_tax_total)}
            </p>
            {data.crypto_months.length === 0 ? (
              <p className="mt-2 text-sm text-zinc-500">Nenhuma venda de cripto encontrada no ano.</p>
            ) : (
              <div className="relative mt-3 overflow-x-auto">
                <table className="w-full min-w-[480px] text-sm">
                  <thead className="text-left text-xs text-zinc-500">
                    <tr>
                      <th className="py-2 pr-3 font-medium">Mês</th>
                      <th className="py-2 pr-3 text-right font-medium">Vendido</th>
                      <th className="py-2 pr-3 text-right font-medium">Ganho</th>
                      <th className="py-2 text-right font-medium">DARF</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {data.crypto_months.map((m) => (
                      <tr key={m.month}>
                        <td className="py-2 pr-3">
                          {formatMonthShort(m.month)}{m.exempt ? " · isento" : ""}{m.incomplete ? " · sem custo em parte" : ""}
                        </td>
                        <td className="py-2 pr-3 text-right tabular-nums">{formatBRL(m.sales)}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{formatBRL(m.gain)}</td>
                        <td className="py-2 text-right tabular-nums">
                          {Number(m.tax) > 0 ? `${formatBRL(m.tax)}${m.due_date ? ` (até ${formatShortDate(m.due_date)})` : ""}` : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <ul className="space-y-1 text-xs text-zinc-500">
            {data.notes.map((n) => <li key={n}>• {n}</li>)}
          </ul>
        </>
      )}
    </div>
  );
}
