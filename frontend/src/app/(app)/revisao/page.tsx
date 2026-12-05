"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";

import { MonthPicker } from "@/components/month-picker";
import { BillSuggestionsCard } from "@/components/planning/bill-suggestions-card";
import { Card, PageHeader } from "@/components/ui";
import { formatBRL, formatMonthShort, formatShortDate, monthRange } from "@/lib/format";
import {
  useCategories,
  useMonthReview,
  useNotDuplicate,
  useReviewCategorize,
  useReviewDeleteTx,
} from "@/lib/queries";
import type { ReviewTx } from "@/lib/types";
import { HelpLink } from "@/components/help/help-link";

function Step({ done, title, children }: { done: boolean; title: string; children: ReactNode }) {
  return (
    <Card>
      <h2 className="flex items-center gap-2 text-base font-semibold">
        <span
          aria-hidden="true"
          className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs ${
            done ? "bg-emerald-600 text-white" : "border-2 border-zinc-300"
          }`}
        >
          {done ? "✓" : ""}
        </span>
        {title}
        <span className="sr-only">{done ? "(em dia)" : "(pendente)"}</span>
      </h2>
      <div className="mt-2">{children}</div>
    </Card>
  );
}

function TxLine({ t }: { t: ReviewTx }) {
  return (
    <span className="min-w-0">
      <span className="block truncate">{t.description}</span>
      <span className="block text-xs text-zinc-500">
        {formatShortDate(t.date)} · {t.account} · {t.imported ? "do extrato" : "digitado"}
      </span>
    </span>
  );
}

export default function ReviewPage() {
  const [month, setMonth] = useState(() => new Date());
  const key = monthRange(month).from.slice(0, 7);
  const { data, isLoading } = useMonthReview(key);
  const categories = useCategories();
  const categorize = useReviewCategorize();
  const remove = useReviewDeleteTx();
  const notDup = useNotDuplicate();

  return (
    <>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <PageHeader title="Revisão do mês" subtitle="O que falta para as contas ficarem em dia." />
          <div className="-mt-2"><HelpLink topic="revisao" /></div>
        </div>
        <MonthPicker month={month} onChange={setMonth} />
      </div>

      {isLoading || !data ? (
        <div className="h-40 animate-pulse rounded-2xl bg-zinc-100" />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <p className="text-sm text-zinc-600 lg:col-span-2">
            {data.open_items === 0
              ? "Tudo em dia neste mês."
              : `${data.open_items} ${data.open_items === 1 ? "item" : "itens"} com pendência.`}
          </p>

          <Step done={data.statements.length === 0} title="Extratos para importar">
            {data.statements.length === 0 ? (
              <p className="text-sm text-zinc-500">Todos os extratos e faturas estão importados.</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {data.statements.map((s) => (
                  <li key={s.account_id} className="flex items-baseline justify-between gap-3">
                    <span>{s.text}</span>
                    <Link href="/importar" className="shrink-0 font-medium text-brand-600">Importar</Link>
                  </li>
                ))}
              </ul>
            )}
          </Step>

          <Step done={data.duplicates.length === 0} title="Possíveis duplicatas">
            {data.duplicates.length === 0 ? (
              <p className="text-sm text-zinc-500">Nenhum lançamento repetido encontrado.</p>
            ) : (
              <ul className="divide-y divide-zinc-100 text-sm">
                {data.duplicates.map((d) => (
                  <li key={d.key} className="py-2.5">
                    <p className="font-semibold tabular-nums">{formatBRL(d.a.amount)}</p>
                    <div className="mt-1 grid gap-2 sm:grid-cols-2">
                      {[d.a, d.b].map((t) => (
                        <div key={t.id} className="flex items-start justify-between gap-2 rounded-lg bg-zinc-50 p-2">
                          <TxLine t={t} />
                          <button type="button" disabled={remove.isPending} onClick={() => remove.mutate(t.id)}
                            className="shrink-0 text-xs font-medium text-rose-700">
                            Excluir este
                          </button>
                        </div>
                      ))}
                    </div>
                    <button type="button" disabled={notDup.isPending} onClick={() => notDup.mutate(d.key)}
                      className="mt-1.5 text-xs font-medium text-brand-600">
                      Não é duplicata
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Step>

          <Step done={data.uncategorized_count === 0} title="Lançamentos sem categoria">
            {data.uncategorized_count === 0 ? (
              <p className="text-sm text-zinc-500">Tudo categorizado.</p>
            ) : (
              <>
                <p className="text-sm text-zinc-600">
                  {data.uncategorized_count} sem categoria. Escolher aqui também ensina o Porquinho para os próximos.
                </p>
                <ul className="mt-2 divide-y divide-zinc-100 text-sm">
                  {data.uncategorized.map((t) => (
                    <li key={t.id} className="flex items-center justify-between gap-3 py-2">
                      <TxLine t={t} />
                      <span className="flex shrink-0 flex-col items-end gap-1">
                        <span className="font-semibold tabular-nums">{formatBRL(t.amount)}</span>
                        <select
                          aria-label={`Categoria de ${t.description}`}
                          defaultValue=""
                          disabled={categorize.isPending}
                          onChange={(e) => e.target.value && categorize.mutate({ id: t.id, category_id: e.target.value })}
                          className="max-w-40 rounded-md border border-zinc-200 bg-white px-1.5 py-1 text-xs"
                        >
                          <option value="">Categoria…</option>
                          {(categories.data ?? [])
                            .filter((c) => c.kind === (t.kind === "income" ? "income" : "expense"))
                            .map((c) => (
                              <option key={c.id} value={c.id}>{c.icon ? `${c.icon} ` : ""}{c.name}</option>
                            ))}
                        </select>
                      </span>
                    </li>
                  ))}
                </ul>
                {data.uncategorized_count > data.uncategorized.length && (
                  <Link href="/transacoes" className="mt-2 inline-block text-sm font-medium text-brand-600">
                    Ver todos em Transações
                  </Link>
                )}
              </>
            )}
          </Step>

          {(data.open_finance ?? []).length > 0 && (
            <Step done={false} title="Open Finance">
              <ul className="space-y-2 text-sm">
                {(data.open_finance ?? []).map((text) => (
                  <li key={text} className="flex items-baseline justify-between gap-3">
                    <span>{text}</span>
                    <Link href="/importar/open-finance" className="shrink-0 font-medium text-brand-600">Resolver</Link>
                  </li>
                ))}
              </ul>
            </Step>
          )}

          {(data.envelopes ?? []).length > 0 && (
            <Step done={false} title="Caixinhas para guardar">
              <ul className="space-y-2 text-sm">
                {(data.envelopes ?? []).map((e) => (
                  <li key={e.id} className="flex items-baseline justify-between gap-3">
                    <span>Falta guardar {formatBRL(e.missing)} na caixinha {e.name}</span>
                    <Link href="/planejamento?aba=caixinhas" className="shrink-0 font-medium text-brand-600">Guardar</Link>
                  </li>
                ))}
              </ul>
            </Step>
          )}

          <Step done={data.bill_suggestions_count === 0} title="Contas fixas sugeridas">
            {data.bill_suggestions_count === 0 ? (
              <p className="text-sm text-zinc-500">Nenhuma conta fixa nova encontrada nos extratos.</p>
            ) : (
              <p className="text-sm text-zinc-600">Confirme as que se repetem todo mês para entrarem no planejamento.</p>
            )}
          </Step>
          {data.bill_suggestions_count > 0 && <BillSuggestionsCard />}

          <Card className="lg:col-span-2">
            <h2 className="text-base font-semibold">Fechamento de {formatMonthShort(data.previous_month)}</h2>
            <p className="mt-1 text-sm text-zinc-600">{data.previous_headline ?? "Sem lançamentos no mês anterior."}</p>
            {data.previous_headline && (
              <Link href={`/fechamento?mes=${data.previous_month}`} className="mt-2 inline-block text-sm font-medium text-brand-600">
                Ver resumo
              </Link>
            )}
          </Card>
        </div>
      )}
    </>
  );
}
