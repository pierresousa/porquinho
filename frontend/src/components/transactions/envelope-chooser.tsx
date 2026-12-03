"use client";

import { useEnvelopes, useSetTransactionEnvelope } from "@/lib/queries";
import type { Transaction } from "@/lib/types";

/** No lançamento: este gasto sai de uma caixinha? (automático pela categoria, nenhuma ou uma escolhida) */
export function EnvelopeChooser({ transaction }: { transaction: Transaction }) {
  const envelopes = useEnvelopes();
  const set = useSetTransactionEnvelope();
  const list = envelopes.data?.envelopes ?? [];
  if (list.length === 0 || transaction.envelope_move) return null;
  if (transaction.kind !== "expense" && transaction.kind !== "fund") return null;

  const value = transaction.envelope_locked ? (transaction.envelope?.id ?? "none") : "auto";
  return (
    <div className="mt-4 border-t border-zinc-100 pt-4">
      <label htmlFor="tx-envelope" className="block text-sm font-medium text-zinc-700">Sai de uma caixinha?</label>
      <select
        id="tx-envelope"
        value={value}
        disabled={set.isPending}
        onChange={(e) => {
          const v = e.target.value;
          set.mutate({ id: transaction.id, envelope_id: v === "auto" || v === "none" ? null : v, auto: v === "auto" });
        }}
        className="mt-1 block w-full rounded-lg border border-zinc-200 bg-white px-3 py-2 text-sm"
      >
        <option value="auto">
          Automático pela categoria{transaction.envelope && !transaction.envelope_locked ? ` (${transaction.envelope.name})` : ""}
        </option>
        <option value="none">Não, conta no mês</option>
        {list.map((e) => (
          <option key={e.id} value={e.id}>{e.icon ? `${e.icon} ` : ""}{e.name}</option>
        ))}
      </select>
      <p className="mt-1 text-xs text-zinc-500">
        Gasto pago pela caixinha aparece no extrato, mas fica fora dos totais do mês, dos orçamentos e da meta.
      </p>
    </div>
  );
}
