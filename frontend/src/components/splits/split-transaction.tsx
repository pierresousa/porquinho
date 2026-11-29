"use client";

import Link from "next/link";
import { useState } from "react";

import { Alert } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { formatBRL } from "@/lib/format";
import { useSplits } from "@/lib/queries";
import type { SplitDetail, Transaction } from "@/lib/types";

/** No lançamento do extrato: mandar para uma divisão de despesas, sem digitar de novo. */
export function SplitThisTransaction({ transaction }: { transaction: Transaction }) {
  const splits = useSplits();
  const [busy, setBusy] = useState<string | null>(null);
  const [done, setDone] = useState<{ id: string; name: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const open = (splits.data ?? []).filter((s) => s.status === "open" && s.my_net !== null);
  const amount = Math.abs(Number(transaction.amount));

  if (transaction.kind !== "expense") return null;
  return (
    <div className="mt-5 border-t border-zinc-100 pt-4">
      <p className="text-sm font-medium text-zinc-800">Dividir com amigos</p>
      {done ? (
        <p className="mt-1 text-sm text-emerald-700">
          ✓ Lançado em{" "}
          <Link href={`/divisoes/${done.id}`} className="font-medium underline underline-offset-2">{done.name}</Link>, pago
          por você e dividido entre todos.
        </p>
      ) : open.length === 0 ? (
        <p className="mt-1 text-xs text-zinc-500">
          Nenhuma divisão aberta. <Link href="/divisoes" className="text-brand-600">Criar divisão</Link>
        </p>
      ) : (
        <>
          <p className="mt-0.5 text-xs text-zinc-500">
            {formatBRL(amount)} entra como pago por você e dividido entre todos. Dá para ajustar depois na divisão.
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {open.map((s) => (
              <button
                key={s.id}
                type="button"
                disabled={busy !== null}
                onClick={async () => {
                  setBusy(s.id);
                  setError(null);
                  try {
                    await api<SplitDetail>(`/splits/${s.id}/expenses`, {
                      method: "POST",
                      json: {
                        description: transaction.description.slice(0, 120), amount: amount.toFixed(2),
                        date: transaction.date, transaction_id: transaction.id,
                      },
                    });
                    setDone({ id: s.id, name: s.name });
                  } catch (err) {
                    setError(err instanceof ApiError ? err.message : "Não foi possível lançar na divisão.");
                  } finally {
                    setBusy(null);
                  }
                }}
                className="rounded-full border border-zinc-200 px-3 py-1.5 text-sm hover:border-brand-300 disabled:opacity-60"
              >
                {busy === s.id ? "Lançando…" : s.name}
              </button>
            ))}
          </div>
        </>
      )}
      {error && <div className="mt-2"><Alert>{error}</Alert></div>}
    </div>
  );
}
