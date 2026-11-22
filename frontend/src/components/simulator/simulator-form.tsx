"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, Segmented, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatAmountInput, parseAmount } from "@/lib/format";
import { useSimulate } from "@/lib/queries";
import type { Simulation } from "@/lib/types";

type Mode = "cash" | "installments";

function nextMonth(offset: number) {
  const d = new Date();
  const m = new Date(d.getFullYear(), d.getMonth() + offset, 1);
  return `${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, "0")}`;
}

export function SimulatorForm({ onResult }: { onResult: (result: Simulation) => void }) {
  const simulate = useSimulate();
  const [mode, setMode] = useState<Mode>("installments");
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  const [installments, setInstallments] = useState("10");
  const [interest, setInterest] = useState("");
  const [balance, setBalance] = useState("");
  const [firstMonth, setFirstMonth] = useState("");
  const [horizon, setHorizon] = useState("12");
  const [error, setError] = useState<string | null>(null);

  const blurMoney = (value: string, set: (v: string) => void) => () => {
    const v = parseAmount(value);
    if (v !== null) set(formatAmountInput(v));
  };

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const total = parseAmount(amount);
    if (!total || total <= 0) {
      setError("Informe o valor da compra.");
      return;
    }
    const rate = interest ? Number(interest.replace(",", ".")) : 0;
    try {
      const result = await simulate.mutateAsync({
        description: description.trim() || "Compra",
        total_amount: total.toFixed(2),
        mode,
        installments: mode === "installments" ? Math.max(Number(installments) || 2, 2) : 1,
        monthly_interest_pct: Number.isFinite(rate) ? rate.toFixed(3) : "0",
        first_due_month: firstMonth ? `${firstMonth}-01` : null,
        current_balance: (parseAmount(balance) ?? 0).toFixed(2),
        horizon_months: Number(horizon),
      });
      onResult(result);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível simular.");
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Simular uma compra</h2>
      <form onSubmit={onSubmit} className="mt-3 space-y-3" noValidate>
        {error && <Alert>{error}</Alert>}
        <Segmented<Mode>
          label="Forma de pagamento"
          value={mode}
          onChange={setMode}
          options={[
            { value: "installments", label: "Parcelado" },
            { value: "cash", label: "À vista" },
          ]}
        />
        <div className="grid grid-cols-2 gap-3">
          <Field
            id="s-desc"
            label="O quê?"
            placeholder="Ex.: Notebook"
            maxLength={120}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <Field
            id="s-amount"
            label="Valor total (R$)"
            inputMode="decimal"
            placeholder="0,00"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            onBlur={blurMoney(amount, setAmount)}
          />
          {mode === "installments" ? (
            <>
              <Field
                id="s-n"
                label="Parcelas"
                inputMode="numeric"
                value={installments}
                onChange={(e) => setInstallments(e.target.value.replace(/\D/g, ""))}
              />
              <Field
                id="s-rate"
                label="Juros ao mês (%)"
                inputMode="decimal"
                placeholder="0 = sem juros"
                value={interest}
                onChange={(e) => setInterest(e.target.value)}
              />
              <Field
                id="s-first"
                label="1ª parcela em"
                type="month"
                min={nextMonth(0)}
                placeholder={nextMonth(1)}
                value={firstMonth}
                onChange={(e) => setFirstMonth(e.target.value)}
                hint="Padrão: próximo mês"
              />
            </>
          ) : (
            <>
              <Field
                id="s-balance"
                label="Saldo disponível hoje (R$)"
                inputMode="decimal"
                placeholder="0,00"
                value={balance}
                onChange={(e) => setBalance(e.target.value)}
                onBlur={blurMoney(balance, setBalance)}
                hint="Somando as contas de onde sairia o dinheiro"
              />
              <Field
                id="s-pay"
                label="Pagamento em"
                type="month"
                min={nextMonth(0)}
                value={firstMonth}
                onChange={(e) => setFirstMonth(e.target.value)}
                hint="Padrão: este mês"
              />
            </>
          )}
          <SelectField id="s-horizon" label="Projetar por" value={horizon} onChange={(e) => setHorizon(e.target.value)}>
            <option value="12">12 meses</option>
            <option value="18">18 meses</option>
            <option value="24">24 meses</option>
          </SelectField>
        </div>
        <Button type="submit" loading={simulate.isPending} className="w-full sm:w-auto">
          Simular
        </Button>
      </form>
    </Card>
  );
}
