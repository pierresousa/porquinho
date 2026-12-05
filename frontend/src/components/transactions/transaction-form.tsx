"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type FormEvent } from "react";

import { Alert, Button, Field, Segmented, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatAmountInput, parseAmount, todayISO } from "@/lib/format";
import { INVESTMENT_ACTION_LABEL, KIND_LABEL } from "@/lib/labels";
import {
  isLearned,
  suggestCategory,
  useAccounts,
  useCategories,
  useDeleteTransaction,
  useSaveTransaction,
  useTags,
} from "@/lib/queries";
import type { InvestmentAction, Transaction, TransactionKind } from "@/lib/types";

type Mode = "expense" | "income" | "other";
type OtherKind = Extract<TransactionKind, "refund" | "transfer" | "card_payment" | "investment">;
type Direction = "out" | "in";

function initialMode(kind: TransactionKind | undefined): Mode {
  // "Pago pela caixinha" é uma despesa no formulário (o servidor mantém a caixinha).
  if (!kind || kind === "expense" || kind === "fund") return "expense";
  if (kind === "income") return "income";
  return "other";
}

/** Formulário de criação/edição. O usuário digita valores positivos; o sinal vem do tipo. */
export function TransactionForm({
  transaction,
  onDone,
}: {
  transaction?: Transaction;
  onDone: () => void;
}) {
  const accounts = useAccounts();
  const categories = useCategories();
  const save = useSaveTransaction();
  const remove = useDeleteTransaction();

  const signed = transaction ? Number(transaction.amount) : 0;
  const [mode, setMode] = useState<Mode>(initialMode(transaction?.kind));
  const [otherKind, setOtherKind] = useState<OtherKind>(
    transaction && initialMode(transaction.kind) === "other"
      ? (transaction.kind as OtherKind)
      : "refund",
  );
  const [direction, setDirection] = useState<Direction>(signed > 0 ? "in" : "out");
  const [action, setAction] = useState<InvestmentAction>(
    transaction?.investment_action ?? (signed > 0 ? "redemption" : "application"),
  );
  const [amount, setAmount] = useState(transaction ? formatAmountInput(signed) : "");
  const [description, setDescription] = useState(transaction?.description ?? "");
  const [date, setDate] = useState(transaction?.date ?? todayISO());
  const [accountId, setAccountId] = useState(transaction?.account.id ?? "");
  const [categoryId, setCategoryId] = useState(transaction?.category?.id ?? "");
  const [notes, setNotes] = useState(transaction?.notes ?? "");
  const [tags, setTags] = useState((transaction?.tags ?? []).join(", "));
  const knownTags = useTags();
  const [installmentNo, setInstallmentNo] = useState(transaction?.installment_no?.toString() ?? "");
  const [installmentTotal, setInstallmentTotal] = useState(
    transaction?.installment_total?.toString() ?? "",
  );
  const [error, setError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  // Categoria sugerida automaticamente enquanto o usuário não escolher uma.
  const [categoryTouched, setCategoryTouched] = useState(Boolean(transaction));
  const [suggestionSource, setSuggestionSource] = useState<string | null>(null);

  const kind: TransactionKind = mode === "other" ? otherKind : mode;
  const hasCategory = kind === "income" || kind === "expense" || kind === "refund";
  // Investimento: aplicação sai, resgate entra; rebalanceamento pode ser nos dois sentidos.
  const hasDirection = kind === "transfer" || kind === "card_payment" || (kind === "investment" && action === "rebalance");
  const categoryKind = kind === "income" ? "income" : "expense";

  const activeAccounts = accounts.data ?? [];
  const selectedAccountId = accountId || activeAccounts[0]?.id || "";

  const categoryOptions = useMemo(
    () => (categories.data ?? []).filter((c) => c.kind === categoryKind),
    [categories.data, categoryKind],
  );
  const categoryValid = categoryOptions.some((c) => c.id === categoryId);

  useEffect(() => {
    const text = description.trim();
    if (categoryTouched || !hasCategory || text.length < 3) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      try {
        const s = await suggestCategory(text, kind);
        if (cancelled) return;
        setCategoryId(s.category_id ?? "");
        setSuggestionSource(s.category_id ? s.source : null);
      } catch {
        /* sugestão é opcional */
      }
    }, 350);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [description, kind, hasCategory, categoryTouched]);

  if (accounts.isSuccess && activeAccounts.length === 0) {
    return (
      <div className="space-y-3 pb-2 text-sm text-zinc-600">
        <p>Para lançar transações, cadastre primeiro uma conta (corrente, cartão ou dinheiro).</p>
        <Link href="/configuracoes#contas" onClick={onDone} className="font-semibold text-brand-600">
          Cadastrar conta →
        </Link>
      </div>
    );
  }

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);

    const value = parseAmount(amount);
    if (value === null || value <= 0) {
      setError("Informe um valor maior que zero.");
      return;
    }
    const negative =
      kind === "expense" || (kind === "investment" && action === "application") || (hasDirection && direction === "out");
    const hasInstallments = installmentNo !== "" || installmentTotal !== "";

    try {
      await save.mutateAsync({
        id: transaction?.id,
        input: {
          account_id: selectedAccountId,
          date,
          description: description.trim(),
          amount: (negative ? -value : value).toFixed(2),
          kind,
          category_id: hasCategory && categoryValid ? categoryId : null,
          notes: notes.trim() || null,
          installment_no: hasInstallments ? Number(installmentNo) || null : null,
          installment_total: hasInstallments ? Number(installmentTotal) || null : null,
          tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
          investment_action: kind === "investment" ? action : null,
        },
      });
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  async function onDelete() {
    if (!transaction) return;
    if (!confirmDelete) {
      setConfirmDelete(true);
      return;
    }
    try {
      await remove.mutateAsync(transaction.id);
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível excluir.");
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      {error && <Alert>{error}</Alert>}

      <Segmented<Mode>
        label="Tipo"
        value={mode}
        onChange={setMode}
        options={[
          { value: "expense", label: "Despesa", activeClass: "text-rose-600" },
          { value: "income", label: "Ganho", activeClass: "text-emerald-600" },
          { value: "other", label: "Outro" },
        ]}
      />

      {mode === "other" && (
        <div className="grid grid-cols-2 gap-3">
          <SelectField
            id="tx-other-kind"
            label="Qual?"
            value={otherKind}
            onChange={(e) => setOtherKind(e.target.value as OtherKind)}
          >
            {(["refund", "transfer", "investment", "card_payment"] as const).map((k) => (
              <option key={k} value={k}>
                {KIND_LABEL[k]}
              </option>
            ))}
          </SelectField>
          {kind === "investment" && (
            <SelectField
              id="tx-investment-action"
              label="Movimento"
              value={action}
              onChange={(e) => setAction(e.target.value as InvestmentAction)}
            >
              {(Object.keys(INVESTMENT_ACTION_LABEL) as InvestmentAction[]).map((a) => (
                <option key={a} value={a}>{INVESTMENT_ACTION_LABEL[a]}</option>
              ))}
            </SelectField>
          )}
          {hasDirection && (
            <SelectField
              id="tx-direction"
              label="Na conta, o dinheiro…"
              value={direction}
              onChange={(e) => setDirection(e.target.value as Direction)}
            >
              <option value="out">saiu</option>
              <option value="in">entrou</option>
            </SelectField>
          )}
        </div>
      )}

      <div className="space-y-1.5">
        <label htmlFor="tx-amount" className="block text-sm font-medium text-zinc-700">
          Valor
        </label>
        <div className="relative">
          <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-lg text-zinc-400">
            R$
          </span>
          <input
            id="tx-amount"
            inputMode="decimal"
            autoComplete="off"
            placeholder="0,00"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            onBlur={() => {
              const v = parseAmount(amount);
              if (v !== null) setAmount(formatAmountInput(v));
            }}
            className={`block w-full rounded-xl border border-zinc-300 bg-white py-3 pl-12 pr-3.5 text-2xl font-semibold shadow-sm outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 ${
              kind === "expense" ? "text-rose-600" : kind === "income" ? "text-emerald-600" : "text-zinc-900"
            }`}
          />
        </div>
      </div>

      <Field
        id="tx-description"
        label="Descrição"
        placeholder="Ex.: Mercado, Uber, Salário"
        maxLength={500}
        value={description}
        onChange={(e) => setDescription(e.target.value)}
      />

      <div className="grid grid-cols-2 gap-3">
        <Field id="tx-date" label="Data" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        <SelectField
          id="tx-account"
          label="Conta"
          value={selectedAccountId}
          onChange={(e) => setAccountId(e.target.value)}
        >
          {activeAccounts.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
          {transaction && !activeAccounts.some((a) => a.id === transaction.account.id) && (
            <option value={transaction.account.id}>{transaction.account.name} (arquivada)</option>
          )}
        </SelectField>
      </div>

      {hasCategory && (
        <SelectField
          id="tx-category"
          label="Categoria"
          value={categoryValid ? categoryId : ""}
          onChange={(e) => {
            setCategoryId(e.target.value);
            setCategoryTouched(true);
            setSuggestionSource(null);
          }}
        >
          <option value="">Sem categoria</option>
          {categoryOptions.map((c) => (
            <option key={c.id} value={c.id}>
              {c.icon ? `${c.icon} ` : ""}
              {c.name}
            </option>
          ))}
        </SelectField>
      )}
      {hasCategory && suggestionSource && categoryValid && (
        <p className="-mt-2 text-xs text-brand-700">
          {isLearned(suggestionSource) ? "✨ Sugerido pelo seu histórico" : "✨ Sugestão automática"} — você pode trocar.
        </p>
      )}

      {kind === "expense" && (
        <div className="grid grid-cols-2 gap-3">
          <Field
            id="tx-installment-no"
            label="Parcela (opcional)"
            inputMode="numeric"
            placeholder="Ex.: 3"
            value={installmentNo}
            onChange={(e) => setInstallmentNo(e.target.value.replace(/\D/g, ""))}
          />
          <Field
            id="tx-installment-total"
            label="de"
            inputMode="numeric"
            placeholder="Ex.: 10"
            value={installmentTotal}
            onChange={(e) => setInstallmentTotal(e.target.value.replace(/\D/g, ""))}
          />
        </div>
      )}

      <Field
        id="tx-tags"
        label="Etiquetas (opcional)"
        hint="Separe por vírgula. Ex.: Viagem Praia — para somar o custo de um evento."
        list="tx-tags-known"
        maxLength={200}
        value={tags}
        onChange={(e) => setTags(e.target.value)}
      />
      <datalist id="tx-tags-known">
        {(knownTags.data ?? []).map((t) => <option key={t.tag} value={t.tag} />)}
      </datalist>

      <Field
        id="tx-notes"
        label="Observações (opcional)"
        maxLength={2000}
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
      />

      <div className="flex flex-col-reverse gap-2 pt-1 sm:flex-row sm:items-center sm:justify-between">
        {transaction ? (
          <button
            type="button"
            onClick={onDelete}
            disabled={remove.isPending}
            className={`rounded-xl px-3 py-2.5 text-sm font-medium transition ${
              confirmDelete ? "bg-red-600 text-white hover:bg-red-700" : "text-red-600 hover:bg-red-50"
            }`}
          >
            {confirmDelete ? "Confirmar exclusão" : "Excluir"}
          </button>
        ) : (
          <span />
        )}
        <Button type="submit" loading={save.isPending} className="sm:min-w-36">
          {transaction ? "Salvar" : "Adicionar"}
        </Button>
      </div>
    </form>
  );
}
