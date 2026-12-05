"use client";

import { formatBRL, formatDayHeader, formatShortDate } from "@/lib/format";
import { KIND_LABEL, kindLabel } from "@/lib/labels";
import { useAccounts } from "@/lib/queries";
import type { Transaction } from "@/lib/types";

/** Nome da conta + de onde ela vem, quando mora em outro espaço (ex.: "Nubank · Família"). */
function useAccountLabel() {
  const { data: accounts = [] } = useAccounts();
  const origin = new Map(accounts.filter((a) => a.home).map((a) => [a.id, a.home!.name]));
  return (t: Transaction) => {
    const home = origin.get(t.account.id);
    return home ? `${t.account.name} (${home})` : t.account.name;
  };
}

function amountClass(t: Transaction) {
  if (t.kind === "transfer" || t.kind === "card_payment" || t.kind === "fund" || t.kind === "investment") {
    return "text-zinc-500";
  }
  return Number(t.amount) < 0 ? "text-zinc-900" : "text-emerald-600";
}

function Bubble({ t }: { t: Transaction }) {
  const fallback = t.kind === "investment" ? "📈" : t.kind === "transfer" || t.kind === "card_payment" ? "↔" : "·";
  return (
    <span
      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-lg"
      style={{ backgroundColor: t.category?.color ? `${t.category.color}1f` : "#f4f4f5" }}
      aria-hidden="true"
    >
      {t.category?.icon ?? fallback}
    </span>
  );
}

function Subtitle({ t, showAuthor, account }: { t: Transaction; showAuthor: boolean; account: string }) {
  const parts = [
    t.category?.name ?? (t.kind === "income" || t.kind === "expense" ? "Sem categoria" : kindLabel(t.kind, t.investment_action)),
    account,
  ];
  if (t.installment_no && t.installment_total) parts.push(`${t.installment_no}/${t.installment_total}`);
  if (showAuthor && t.created_by) parts.push(`por ${t.created_by.name.split(" ")[0]}`);
  if (t.split_parent_id) parts.push("parte de divisão");
  if (t.kind === "fund" && t.envelope) parts.push(`pago pela caixinha ${t.envelope.name}`);
  for (const tag of t.tags ?? []) parts.push(`#${tag}`);
  return <span className="block truncate text-xs text-zinc-500">{parts.join(" · ")}</span>;
}

/** Lista de transações: tabela no desktop, cards agrupados por dia no celular. */
export function TransactionList({
  items,
  showAuthor,
  onSelect,
}: {
  items: Transaction[];
  showAuthor: boolean;
  onSelect: (t: Transaction) => void;
}) {
  const accountLabel = useAccountLabel();
  const byDay = new Map<string, Transaction[]>();
  for (const t of items) {
    const list = byDay.get(t.date) ?? [];
    list.push(t);
    byDay.set(t.date, list);
  }

  return (
    <>
      {/* Celular */}
      <div className="space-y-4 md:hidden">
        {[...byDay.entries()].map(([day, list]) => (
          <section key={day}>
            <h3 className="mb-1.5 px-1 text-xs font-semibold uppercase tracking-wide text-zinc-500">
              {formatDayHeader(day)}
            </h3>
            <ul className="divide-y divide-zinc-100 overflow-hidden rounded-2xl border border-zinc-200 bg-white">
              {list.map((t) => (
                <li key={t.id}>
                  <button
                    type="button"
                    onClick={() => onSelect(t)}
                    className="flex w-full items-center gap-3 px-3.5 py-3 text-left transition active:bg-zinc-50"
                  >
                    <Bubble t={t} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{t.description}</span>
                      <Subtitle t={t} showAuthor={showAuthor} account={accountLabel(t)} />
                    </span>
                    <span className={`shrink-0 text-sm font-semibold ${amountClass(t)}`}>
                      {formatBRL(t.amount)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>

      {/* Desktop */}
      <div className="hidden overflow-hidden rounded-2xl border border-zinc-200 bg-white md:block">
        <table className="w-full text-sm">
          <thead className="border-b border-zinc-200 bg-zinc-50 text-left text-xs font-semibold uppercase tracking-wide text-zinc-500">
            <tr>
              <th className="w-20 px-4 py-3">Data</th>
              <th className="px-4 py-3">Descrição</th>
              <th className="px-4 py-3">Categoria</th>
              <th className="px-4 py-3">Conta</th>
              <th className="px-4 py-3 text-right">Valor</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-100">
            {items.map((t) => (
              <tr
                key={t.id}
                onClick={() => onSelect(t)}
                className="cursor-pointer transition hover:bg-brand-50/40"
              >
                <td className="px-4 py-3 text-zinc-500">{formatShortDate(t.date)}</td>
                <td className="max-w-xs px-4 py-3">
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelect(t);
                    }}
                    className="block max-w-full truncate text-left font-medium hover:text-brand-700"
                  >
                    {t.description}
                  </button>
                  {(showAuthor || (t.installment_no && t.installment_total) || t.split_parent_id || t.kind === "fund" || (t.tags ?? []).length > 0) && (
                    <span className="block text-xs text-zinc-500">
                      {[
                        t.installment_no && t.installment_total
                          ? `Parcela ${t.installment_no}/${t.installment_total}`
                          : null,
                        showAuthor && t.created_by ? `por ${t.created_by.name}` : null,
                        t.split_parent_id ? "parte de divisão" : null,
                        t.kind === "fund" && t.envelope ? `pago pela caixinha ${t.envelope.name}` : null,
                        ...(t.tags ?? []).map((tag) => `#${tag}`),
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                  )}
                </td>
                <td className="px-4 py-3">
                  {t.category ? (
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-zinc-100 px-2.5 py-1 text-xs font-medium text-zinc-700">
                      {t.category.icon && <span aria-hidden="true">{t.category.icon}</span>}
                      {t.category.name}
                    </span>
                  ) : (
                    <span className="text-xs text-zinc-400">
                      {t.kind === "transfer" || t.kind === "card_payment" || t.kind === "investment"
                        ? kindLabel(t.kind, t.investment_action) : "Sem categoria"}
                    </span>
                  )}
                </td>
                <td className="px-4 py-3 text-zinc-600">{accountLabel(t)}</td>
                <td className={`px-4 py-3 text-right font-semibold ${amountClass(t)}`}>
                  {formatBRL(t.amount)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
