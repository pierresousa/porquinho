"use client";

import { useMemo, useState } from "react";

import { Card, Field, Segmented } from "@/components/ui";
import { compareCashVsInstallments, type TaxMode } from "@/lib/cash-vs-installments";
import { formatBRL, parseAmount } from "@/lib/format";
import { useRates } from "@/lib/queries";

function pct(v: number, digits = 2) {
  return `${v.toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits })}%`;
}

/** À vista ou parcelado: o dinheiro que não sai à vista fica rendendo (Selic/CDI menos IR) até cada parcela. */
export function CashOrInstallments() {
  const rates = useRates();
  const [cash, setCash] = useState("");
  const [count, setCount] = useState("10");
  const [installment, setInstallment] = useState("");
  const [first, setFirst] = useState<"1" | "0">("1");
  const [cdiPct, setCdiPct] = useState("100");
  const [tax, setTax] = useState<TaxMode>("regressive");
  const [showRows, setShowRows] = useState(false);

  const cdi = rates.data ? Number(rates.data.cdi) : null;
  const annual = cdi !== null ? (cdi * (Number(cdiPct.replace(",", ".")) || 0)) / 100 : null;
  const cashValue = parseAmount(cash);
  const n = Math.max(0, Math.min(120, Math.floor(Number(count) || 0)));
  const each = parseAmount(installment);

  const result = useMemo(() => {
    if (!cashValue || !each || !n || annual === null) return null;
    return compareCashVsInstallments({
      cashPrice: cashValue, installments: n, installmentValue: each,
      firstDueMonths: first === "0" ? 0 : 1, annualRatePct: annual, tax,
    });
  }, [cashValue, each, n, annual, first, tax]);

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <Card>
        <h2 className="text-base font-semibold">À vista ou parcelado?</h2>
        <p className="mt-0.5 text-sm text-zinc-500">
          Se parcelar, o dinheiro do à vista fica aplicado e paga cada parcela no mês dela.
        </p>
        <div className="mt-4 space-y-3">
          <Field id="cvi-cash" label="Preço à vista (R$)" inputMode="decimal" placeholder="1.000,00" value={cash}
            onChange={(e) => setCash(e.target.value)} />
          <div className="grid grid-cols-[6rem_1fr] gap-2">
            <Field id="cvi-count" label="Parcelas" inputMode="numeric" value={count}
              onChange={(e) => setCount(e.target.value.replace(/\D/g, ""))} />
            <Field id="cvi-each" label="Valor de cada parcela (R$)" inputMode="decimal" placeholder="100,00"
              value={installment} onChange={(e) => setInstallment(e.target.value)}
              hint={each && n ? `Total parcelado: ${formatBRL(each * n)}` : undefined} />
          </div>
          <Segmented label="Primeira parcela" value={first} onChange={setFirst}
            options={[{ value: "1", label: "Daqui a 1 mês" }, { value: "0", label: "Hoje" }]} />
          <div className="grid grid-cols-[7rem_1fr] items-end gap-2">
            <Field id="cvi-cdi" label="% do CDI" inputMode="decimal" value={cdiPct}
              onChange={(e) => setCdiPct(e.target.value)} />
            <p className="pb-2 text-xs text-zinc-500">
              {rates.isPending ? "Buscando a Selic…" : cdi !== null && (
                <>CDI {pct(cdi)} a.a. (Selic {pct(Number(rates.data!.selic))}
                  {rates.data!.source === "fallback" ? ", estimada" : ""}) → rende {pct(annual ?? 0)} a.a.</>
              )}
            </p>
          </div>
          <Segmented label="Imposto de renda" value={tax} onChange={setTax}
            options={[{ value: "regressive", label: "Tabela regressiva" }, { value: "exempt", label: "Isento" }]} />
          <p className="text-xs text-zinc-500">
            Regressiva: CDB, Tesouro Selic e fundos DI (22,5% até 6 meses, 20% até 1 ano, 17,5% até 2 anos, depois 15%).
            Isento: LCI, LCA e poupança.
          </p>
        </div>
      </Card>

      <div>
        {!result ? (
          <div className="rounded-2xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500">
            Informe o preço à vista, as parcelas e o valor de cada uma para ver qual opção vale mais.
          </div>
        ) : (
          <Card>
            <p className="text-xs font-medium text-zinc-500">Melhor opção</p>
            <p className="mt-1 text-2xl font-semibold text-zinc-900">
              {result.best === "tie" ? "Tanto faz" : result.best === "installments" ? "Parcelado" : "À vista"}
            </p>
            <p className="mt-1 text-sm text-zinc-700">
              {result.best === "tie" ? (
                "As duas opções custam praticamente o mesmo em dinheiro de hoje."
              ) : result.best === "installments" ? (
                <>Você fica <strong>{formatBRL(result.advantage)}</strong> mais rico em dinheiro de hoje. No fim das
                  parcelas, sobram <strong>{formatBRL(result.leftoverAtEnd)}</strong> aplicados, já sem IR.</>
              ) : (
                <>À vista economiza <strong>{formatBRL(-result.advantage)}</strong> em dinheiro de hoje: o desconto vale
                  mais que o rendimento. No fim do prazo, seria <strong>{formatBRL(result.leftoverAtEnd)}</strong> a mais.</>
              )}
            </p>

            <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
              <div>
                <dt className="text-xs text-zinc-500">À vista</dt>
                <dd className="font-semibold tabular-nums">{formatBRL(cashValue!)}</dd>
              </div>
              <div>
                <dt className="text-xs text-zinc-500">Parcelado, em dinheiro de hoje</dt>
                <dd className="font-semibold tabular-nums">{formatBRL(result.installmentsToday)}</dd>
                <dd className="text-xs text-zinc-500">soma das parcelas {formatBRL(result.totalInstallments)}</dd>
              </div>
              <div>
                <dt className="text-xs text-zinc-500">Juros do parcelado</dt>
                <dd className="font-semibold tabular-nums">
                  {result.impliedMonthlyRatePct === null ? "—"
                    : Math.abs(result.impliedMonthlyRatePct) < 0.005 ? "Sem juros"
                      : `${pct(result.impliedMonthlyRatePct)} a.m.`}
                </dd>
                {result.impliedMonthlyRatePct !== null && Math.abs(result.impliedMonthlyRatePct) >= 0.005 && (
                  <dd className="text-xs text-zinc-500">
                    {pct((Math.pow(1 + result.impliedMonthlyRatePct / 100, 12) - 1) * 100)} a.a.
                  </dd>
                )}
              </div>
              <div>
                <dt className="text-xs text-zinc-500">Seu dinheiro rende, líquido</dt>
                <dd className="font-semibold tabular-nums">{pct(result.netAnnualRatePct)} a.a.</dd>
                <dd className="text-xs text-zinc-500">no prazo médio das parcelas</dd>
              </div>
            </dl>

            <p className="mt-4 rounded-xl bg-zinc-50 px-3.5 py-2.5 text-sm text-zinc-700">
              À vista só compensa se sair por menos de <strong>{formatBRL(result.breakEvenCash)}</strong>
              {cashValue && result.totalInstallments > 0
                ? ` (desconto acima de ${pct(Math.max(0, (1 - result.breakEvenCash / result.totalInstallments) * 100), 1)} sobre o parcelado)`
                : ""}.
            </p>

            <button type="button" className="mt-3 text-sm font-medium text-brand-600" onClick={() => setShowRows((v) => !v)}>
              {showRows ? "Esconder as parcelas" : "Ver parcela a parcela"}
            </button>
            {showRows && (
              <div className="mt-2 overflow-x-auto">
                <table className="w-full min-w-[420px] text-sm">
                  <thead className="text-left text-xs text-zinc-500">
                    <tr>
                      <th className="py-1.5 pr-3 font-medium">Parcela</th>
                      <th className="py-1.5 pr-3 font-medium">Vence</th>
                      <th className="py-1.5 pr-3 text-right font-medium">IR</th>
                      <th className="py-1.5 text-right font-medium">Separar hoje</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {result.rows.map((row) => (
                      <tr key={row.number}>
                        <td className="py-1.5 pr-3">{row.number}ª · {formatBRL(row.value)}</td>
                        <td className="py-1.5 pr-3">{row.month === 0 ? "hoje" : `em ${row.month} ${row.month === 1 ? "mês" : "meses"}`}</td>
                        <td className="py-1.5 pr-3 text-right">{pct(row.irPct, 1)}</td>
                        <td className="py-1.5 text-right tabular-nums">{formatBRL(row.setAsideToday)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <p className="mt-3 text-xs text-zinc-500">
              Considera a taxa de hoje constante e meses de 30 dias. Não inclui IOF (zero a partir de 30 dias) nem taxas.
            </p>
          </Card>
        )}
      </div>
    </div>
  );
}
