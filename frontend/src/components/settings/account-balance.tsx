"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Field, SecondaryButton } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { formatBRL, formatShortDate, parseAmount, todayISO } from "@/lib/format";
import { useBalanceAction } from "@/lib/queries";
import type { AccountBalanceView } from "@/lib/types";

/** Saldo opcional de uma conta corrente/dinheiro: foto num dia + lançamentos depois dela. */
export function AccountBalance({ accountId, view }: { accountId: string; view: AccountBalanceView | undefined }) {
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState(todayISO());
  const [amount, setAmount] = useState("");
  const [error, setError] = useState<string | null>(null);
  const add = useBalanceAction((body: object) => api(`/accounts/${accountId}/balances`, { method: "POST", json: body }));
  const remove = useBalanceAction((id: string) => api(`/accounts/${accountId}/balances/${id}`, { method: "DELETE" }));

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const raw = amount.trim();
    const negative = raw.startsWith("-");
    const value = parseAmount(raw.replace(/^-/, ""));
    if (value === null) return setError("Informe o saldo.");
    try {
      await add.mutateAsync({ date, amount: (negative ? -value : value).toFixed(2) });
      setAmount("");
      setOpen(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  return (
    <div className="mt-1 text-xs">
      {view?.estimate != null && view.as_of ? (
        <p className="text-zinc-600">
          Saldo <strong className="tabular-nums text-zinc-800">{formatBRL(view.estimate)}</strong> em{" "}
          {formatShortDate(view.as_of)}
          <span className="text-zinc-400"> (último lançamento conhecido)</span>
        </p>
      ) : null}
      {view?.gaps.map((g) => (
        <p key={`${g.date_from}-${g.date_to}`} className="mt-1 rounded-lg bg-amber-50 px-2 py-1 text-amber-800">⚠️ {g.text}</p>
      ))}
      {!open ? (
        <button type="button" className="mt-0.5 font-medium text-brand-600" onClick={() => setOpen(true)}>
          {view?.snapshots.length ? "Saldos informados" : "Informar saldo (opcional)"}
        </button>
      ) : (
        <div className="mt-2 rounded-xl bg-zinc-50 p-3">
          <p className="text-zinc-600">
            O saldo vale para o fim do dia escolhido. Depois dele, o Porquinho soma as entradas e tira as saídas
            importadas. Extratos em OFX e o PDF do Inter já trazem o saldo sozinhos.
          </p>
          {view && view.snapshots.length > 0 && (
            <ul className="mt-2 space-y-1">
              {view.snapshots.map((s) => (
                <li key={s.id} className="flex items-center justify-between gap-2">
                  <span>
                    {formatShortDate(s.date)}: <strong className="tabular-nums">{formatBRL(s.amount)}</strong>{" "}
                    <span className="text-zinc-400">{s.source === "statement" ? "do extrato" : s.source === "pluggy" ? "do Open Finance" : "informado"}</span>
                  </span>
                  {s.source === "manual" && (
                    <button type="button" className="text-zinc-400 hover:text-red-600" onClick={() => remove.mutate(s.id)}>
                      Remover
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
          <form onSubmit={onSubmit} className="mt-2 flex flex-wrap items-end gap-2">
            <div className="w-36">
              <Field id={`bal-date-${accountId}`} label="Dia" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
            </div>
            <div className="w-36">
              <Field id={`bal-amount-${accountId}`} label="Saldo no fim do dia (R$)" inputMode="decimal" placeholder="0,00"
                value={amount} onChange={(e) => setAmount(e.target.value)} />
            </div>
            <Button type="submit" loading={add.isPending}>Salvar</Button>
            <SecondaryButton type="button" onClick={() => setOpen(false)}>Fechar</SecondaryButton>
          </form>
          {error && <div className="mt-2"><Alert>{error}</Alert></div>}
        </div>
      )}
    </div>
  );
}
