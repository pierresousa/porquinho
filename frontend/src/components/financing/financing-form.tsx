"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, Segmented } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatAmountInput, parseAmount } from "@/lib/format";
import { useCreateFinancing } from "@/lib/queries";
import type { AmortizationSystem } from "@/lib/types";

/** Cadastro manual (para bancos cujo extrato ainda não leio). */
export function FinancingForm({ onDone, onCancel }: { onDone: (id: string) => void; onCancel: () => void }) {
  const create = useCreateFinancing();
  const [name, setName] = useState("");
  const [lender, setLender] = useState("");
  const [system, setSystem] = useState<AmortizationSystem>("price");
  const [principal, setPrincipal] = useState("");
  const [rate, setRate] = useState("");
  const [term, setTerm] = useState("");
  const [firstDue, setFirstDue] = useState("");
  const [index, setIndex] = useState("");
  const [fees, setFees] = useState("");
  const [downPayment, setDownPayment] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const p = parseAmount(principal);
    const r = Number(rate.replace(",", "."));
    const n = Number(term);
    if (!name.trim()) return setError("Dê um nome (ex.: Apartamento, Carro).");
    if (!p || p <= 0) return setError("Informe o valor financiado.");
    if (!Number.isFinite(r) || r < 0) return setError("Informe a taxa de juros ao ano.");
    if (!Number.isInteger(n) || n < 1) return setError("Informe o prazo em meses.");
    if (!firstDue) return setError("Informe a data da 1ª prestação.");
    try {
      const created = await create.mutateAsync({
        name: name.trim(),
        lender: lender.trim() || null,
        system,
        principal: p.toFixed(2),
        annual_rate: r.toFixed(4),
        term_months: n,
        first_due: firstDue,
        index_name: index.trim() ? "TR" : null,
        index_monthly_pct: (Number(index.replace(",", ".")) || 0).toFixed(4),
        monthly_fees: (parseAmount(fees) ?? 0).toFixed(2),
        down_payment: parseAmount(downPayment) ? parseAmount(downPayment)!.toFixed(2) : null,
      });
      onDone(created.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <h2 className="text-base font-semibold">Cadastrar financiamento</h2>
        <button type="button" onClick={onCancel} className="text-sm text-zinc-500">
          Cancelar
        </button>
      </div>
      <form onSubmit={onSubmit} className="mt-4 space-y-3" noValidate>
        {error && <Alert>{error}</Alert>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="fm-name" label="Nome" placeholder="Ex.: Carro" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
          <Field id="fm-lender" label="Banco (opcional)" value={lender} maxLength={60} onChange={(e) => setLender(e.target.value)} />
          <Field
            id="fm-principal"
            label="Valor financiado (R$)"
            inputMode="decimal"
            value={principal}
            onChange={(e) => setPrincipal(e.target.value)}
            onBlur={() => {
              const v = parseAmount(principal);
              if (v !== null) setPrincipal(formatAmountInput(v));
            }}
          />
          <Field id="fm-rate" label="Juros (% ao ano)" inputMode="decimal" placeholder="Ex.: 9,5" value={rate} onChange={(e) => setRate(e.target.value)} />
          <Field id="fm-term" label="Prazo (meses)" inputMode="numeric" value={term} onChange={(e) => setTerm(e.target.value.replace(/\D/g, ""))} />
          <Field id="fm-first" label="1ª prestação" type="date" value={firstDue} onChange={(e) => setFirstDue(e.target.value)} />
          <Field id="fm-index" label="Correção TR (% ao mês, opcional)" inputMode="decimal" placeholder="0" value={index} onChange={(e) => setIndex(e.target.value)} />
          <Field id="fm-fees" label="Seguros e taxas por mês (R$)" inputMode="decimal" placeholder="0,00" value={fees} onChange={(e) => setFees(e.target.value)} />
          <Field id="fm-down" label="Entrada (R$, opcional)" inputMode="decimal" placeholder="0,00" hint="Inclua o FGTS usado na compra."
            value={downPayment} onChange={(e) => setDownPayment(e.target.value)} />
        </div>
        <div className="sm:w-72">
          <p className="mb-1 text-sm font-medium text-zinc-700">Sistema de amortização</p>
          <Segmented
            label="Sistema de amortização"
            value={system}
            onChange={setSystem}
            options={[
              { value: "price", label: "Price (parcela fixa)" },
              { value: "sac", label: "SAC" },
            ]}
          />
        </div>
        <p className="text-xs text-zinc-500">
          As parcelas já vencidas são consideradas pagas. Se você já amortizou por fora, registre depois em “Amortizar”.
        </p>
        <Button type="submit" loading={create.isPending}>
          Salvar
        </Button>
      </form>
    </Card>
  );
}
