"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { MonthPicker } from "@/components/month-picker";
import { Sheet } from "@/components/sheet";
import { SplitThisTransaction } from "@/components/splits/split-transaction";
import { EnvelopeChooser } from "@/components/transactions/envelope-chooser";
import { SplitEditor } from "@/components/transactions/split-editor";
import { TransactionForm } from "@/components/transactions/transaction-form";
import { TransactionList } from "@/components/transactions/transaction-list";
import { Button, Card, FilterSelect, PageHeader, SecondaryButton } from "@/components/ui";
import { useAuth } from "@/lib/auth-context";
import { addMonths, formatBRL, monthRange } from "@/lib/format";
import { KIND_LABEL } from "@/lib/labels";
import { useAccounts, useCategories, useTransactions } from "@/lib/queries";
import type { Transaction, TransactionKind } from "@/lib/types";


export default function TransactionsPage() {
  const { activeWorkspace } = useAuth();
  const [month, setMonth] = useState(() => addMonths(new Date(), 0));
  const [accountId, setAccountId] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [kind, setKind] = useState<TransactionKind | "">("");
  const [search, setSearch] = useState("");
  const [tag, setTag] = useState("");
  // Link direto: /transacoes?etiqueta=Viagem%20Praia mostra o evento inteiro (sem filtro de mês).
  useEffect(() => {
    const wanted = new URLSearchParams(window.location.search).get("etiqueta");
    if (wanted) setTag(wanted);
  }, []);
  const [editing, setEditing] = useState<Transaction | null>(null);
  const [creating, setCreating] = useState(false);

  const range = monthRange(month);
  const filters = useMemo(
    () => ({
      date_from: tag ? undefined : range.from,
      date_to: tag ? undefined : range.to,
      tag: tag || undefined,
      account_id: accountId || undefined,
      category_id: categoryId === "none" ? undefined : categoryId || undefined,
      uncategorized: categoryId === "none" || undefined,
      kind: kind || undefined,
      q: search.trim() || undefined,
    }),
    [range.from, range.to, accountId, categoryId, kind, search, tag],
  );

  const transactions = useTransactions(filters);
  const accounts = useAccounts();
  const categories = useCategories();
  const pages = transactions.data?.pages;
  // Totais vêm do servidor (do filtro inteiro); a lista junta as páginas já carregadas.
  const page = pages?.length
    ? { ...pages[0], items: pages.flatMap((p) => p.items), total: pages[pages.length - 1].total }
    : undefined;
  const showAuthor = activeWorkspace?.type === "group";
  const noAccounts = accounts.isSuccess && accounts.data.length === 0;

  const closeSheet = useCallback(() => {
    setEditing(null);
    setCreating(false);
  }, []);

  return (
    <>
      <div className="flex items-start justify-between gap-3">
        <PageHeader title="Transações" />
        <div className="flex shrink-0 gap-2">
          <Link
            href="/importar"
            className="inline-flex items-center rounded-xl border border-zinc-200 bg-white px-3.5 py-2.5 text-sm font-medium text-zinc-700 shadow-sm transition hover:border-brand-300"
          >
            Importar
          </Link>
          <Button onClick={() => setCreating(true)} className="shrink-0">
            <span aria-hidden="true" className="text-lg leading-none">+</span>
            Nova
          </Button>
        </div>
      </div>

      {noAccounts && (
        <Card className="mb-4 border-brand-200 bg-brand-50/60">
          <p className="text-sm text-zinc-700">
            Você ainda não tem contas cadastradas.{" "}
            <Link href="/configuracoes#contas" className="font-semibold text-brand-700">
              Cadastre sua primeira conta
            </Link>{" "}
            para começar a lançar.
          </p>
        </Card>
      )}

      {tag && (
        <div className="mb-3 flex items-center justify-between gap-3 rounded-2xl bg-brand-50 px-4 py-3 text-sm">
          <span>Etiqueta <strong>#{tag}</strong> — todos os meses</span>
          <button type="button" className="font-medium text-brand-700" onClick={() => {
            setTag("");
            window.history.replaceState(null, "", "/transacoes");
          }}>Limpar</button>
        </div>
      )}

      {/* Mês */}
      <div className={`mb-3 ${tag ? "hidden" : ""}`}>
        <MonthPicker
          month={month}
          onChange={setMonth}
        />
      </div>

      {/* Filtros */}
      <div className="relative -mx-4 mb-4 flex gap-2 overflow-x-auto px-4 pb-1 md:mx-0 md:flex-wrap md:px-0">
        <input
          type="search"
          placeholder="Buscar descrição"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-44 shrink-0 rounded-xl border border-zinc-200 bg-white px-3 py-2 text-sm shadow-sm outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 md:w-56"
        />
        <FilterSelect label="Conta" value={accountId} onChange={(e) => setAccountId(e.target.value)}>
          <option value="">Todas as contas</option>
          {(accounts.data ?? []).map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect label="Categoria" value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
          <option value="">Todas as categorias</option>
          <option value="none">Sem categoria</option>
          {(categories.data ?? []).map((c) => (
            <option key={c.id} value={c.id}>
              {c.icon ? `${c.icon} ` : ""}
              {c.name}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect
          label="Tipo"
          value={kind}
          onChange={(e) => setKind(e.target.value as TransactionKind | "")}
        >
          <option value="">Todos os tipos</option>
          {(Object.keys(KIND_LABEL) as TransactionKind[]).map((k) => (
            <option key={k} value={k}>
              {KIND_LABEL[k]}
            </option>
          ))}
        </FilterSelect>
      </div>

      {/* Totais do filtro */}
      <div className="mb-4 grid grid-cols-3 gap-2 sm:gap-3">
        <Card className="p-3 sm:p-4">
          <p className="text-[11px] font-medium text-zinc-500 sm:text-xs">Ganhos</p>
          <p className="mt-0.5 truncate text-sm font-semibold text-emerald-600 sm:text-lg">
            {page ? formatBRL(page.totals.income) : "—"}
          </p>
        </Card>
        <Card className="p-3 sm:p-4">
          <p className="text-[11px] font-medium text-zinc-500 sm:text-xs">Despesas</p>
          <p className="mt-0.5 truncate text-sm font-semibold text-rose-600 sm:text-lg">
            {page ? formatBRL(page.totals.expense) : "—"}
          </p>
        </Card>
        <Card className="p-3 sm:p-4">
          <p className="text-[11px] font-medium text-zinc-500 sm:text-xs">Saldo</p>
          <p
            className={`mt-0.5 truncate text-sm font-semibold sm:text-lg ${
              page && Number(page.totals.net) < 0 ? "text-rose-600" : "text-zinc-900"
            }`}
          >
            {page ? formatBRL(page.totals.net) : "—"}
          </p>
        </Card>
      </div>

      {/* Lista */}
      {transactions.isPending ? (
        <div className="space-y-2" aria-busy="true">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="h-16 animate-pulse rounded-2xl bg-zinc-200/60" />
          ))}
        </div>
      ) : transactions.isError ? (
        <Card>
          <p className="text-sm text-red-600">Não foi possível carregar as transações.</p>
          <SecondaryButton className="mt-3" onClick={() => transactions.refetch()}>
            Tentar de novo
          </SecondaryButton>
        </Card>
      ) : page && page.items.length > 0 ? (
        <>
          <TransactionList items={page.items} showAuthor={showAuthor} onSelect={setEditing} />
          <div className="mt-4 flex flex-col items-center gap-2 text-xs text-zinc-500">
            <span>
              {page.items.length} de {page.total} lançamento{page.total === 1 ? "" : "s"}
            </span>
            {transactions.hasNextPage && (
              <SecondaryButton
                onClick={() => transactions.fetchNextPage()}
                disabled={transactions.isFetchingNextPage}
              >
                {transactions.isFetchingNextPage ? "Carregando…" : "Mostrar mais"}
              </SecondaryButton>
            )}
            {transactions.isFetchNextPageError && (
              <span className="text-red-600">Não foi possível carregar mais. Toque em Mostrar mais de novo.</span>
            )}
          </div>
        </>
      ) : (
        <Card className="text-center">
          <p className="text-sm text-zinc-500">Nenhum lançamento neste período.</p>
        </Card>
      )}

      <Sheet
        open={creating || editing !== null}
        title={editing ? "Editar lançamento" : "Novo lançamento"}
        onClose={closeSheet}
      >
        <TransactionForm key={editing?.id ?? "new"} transaction={editing ?? undefined} onDone={closeSheet} />
        {editing && ["expense", "income", "refund"].includes(editing.kind) && (
          <SplitEditor key={`cat-split-${editing.id}`} transaction={editing} onDone={closeSheet} />
        )}
        {editing && <EnvelopeChooser key={`env-${editing.id}`} transaction={editing} />}
        {editing && <SplitThisTransaction key={`split-${editing.id}`} transaction={editing} />}
      </Sheet>
    </>
  );
}
