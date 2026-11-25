"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";

import { CompanionsInput } from "@/components/splits/companions-input";
import { NetBadge } from "@/components/splits/net-badge";
import { Alert, Button, Card, Field, SecondaryButton, SelectField } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatAmountInput, formatBRL, formatShortDate, parseAmount, todayISO } from "@/lib/format";
import { useSplit, useSplitAction, useSplitJoinOptions } from "@/lib/queries";
import type { SplitDetail } from "@/lib/types";

type Expense = SplitDetail["expenses"][number];

function message(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback;
}

export function SplitDetailView({ id }: { id: string }) {
  const split = useSplit(id);
  if (split.isLoading) return <p className="text-sm text-zinc-500">Carregando…</p>;
  if (!split.data) {
    return (
      <Card>
        <p className="text-sm text-zinc-600">Divisão não encontrada.</p>
        <Link href="/divisoes" className="mt-3 inline-block text-sm font-medium text-brand-600">
          Voltar para as divisões
        </Link>
      </Card>
    );
  }
  return <Loaded data={split.data} />;
}

function Loaded({ data }: { data: SplitDetail }) {
  const open = data.status === "open";
  const participating = data.my_participant_id !== null;
  const [editing, setEditing] = useState<Expense | null>(null);
  const formRef = useRef<HTMLDivElement>(null);

  function startEdit(expense: Expense) {
    setEditing(expense);
    requestAnimationFrame(() => formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  }
  return (
    <>
      <header className="mb-6">
        <Link href="/divisoes" className="text-sm text-zinc-500 hover:text-zinc-800">
          ← Divisões
        </Link>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-zinc-900">
          {data.name}
          {!open && <span className="ml-2 align-middle rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-medium text-zinc-500">encerrada</span>}
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          {formatBRL(data.total_spent)} gastos · {data.people} {data.people === 1 ? "pessoa" : "pessoas"}
          {data.per_person && ` · ${formatBRL(data.per_person)} por pessoa`}
          {data.created_by_name && ` · criada por ${data.created_by_name}`}
        </p>
      </header>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-4">
          <BalancesCard data={data} />
          <SettlementsCard data={data} />
          <div ref={formRef} className="scroll-mt-4">
            {open && (participating || editing) && (
              <ExpenseForm key={editing?.id ?? "new"} data={data} editing={editing} onDone={() => setEditing(null)} />
            )}
          </div>
        </div>
        <div className="space-y-4">
          <ExpensesCard data={data} onEdit={startEdit} />
          <PaymentsCard data={data} />
          <ParticipantsCard data={data} />
          {open && participating && <InviteCard id={data.id} />}
          {data.is_owner && <OwnerCard data={data} />}
        </div>
      </div>
    </>
  );
}

function BalancesCard({ data }: { data: SplitDetail }) {
  return (
    <Card>
      <h2 className="text-base font-semibold">Saldos</h2>
      <p className="mt-1 text-xs text-zinc-500">Quanto cada parte pagou, quanto era a parte dela e o que sobra.</p>
      <ul className="mt-3 divide-y divide-zinc-100">
        {data.participants.map((p) => (
          <li key={p.id} className="flex items-center gap-3 py-2.5">
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-zinc-900">
                {p.name}
                {p.is_me && <span className="ml-1 text-xs font-normal text-zinc-400">(você)</span>}
              </p>
              <p className="truncate text-xs text-zinc-500">
                pagou {formatBRL(p.paid)} · parte {formatBRL(p.share)}
                {p.weight > 1 && ` · ${p.weight} pessoas`}
              </p>
            </div>
            <NetBadge net={p.net} />
          </li>
        ))}
      </ul>
    </Card>
  );
}

function SettlementsCard({ data }: { data: SplitDetail }) {
  const pay = useSplitAction(data.id, (s: { from: string; to: string; amount: string }) =>
    api<SplitDetail>(`/splits/${data.id}/payments`, {
      method: "POST",
      json: { from_participant: s.from, to_participant: s.to, amount: s.amount, date: todayISO() },
    }),
  );
  const [error, setError] = useState<string | null>(null);
  const canAct = data.status === "open" && data.my_participant_id !== null;

  return (
    <Card>
      <h2 className="text-base font-semibold">Quem paga quem</h2>
      {data.settlements.length === 0 ? (
        <p className="mt-3 text-sm text-zinc-500">
          {data.expenses.length ? "Tudo certo: ninguém deve nada. 🎉" : "Lance as despesas para ver o acerto."}
        </p>
      ) : (
        <ul className="mt-3 space-y-2">
          {data.settlements.map((s) => (
            <li key={`${s.from_participant}-${s.to_participant}`}
              className="flex flex-wrap items-center gap-2 rounded-xl bg-zinc-50 px-3 py-2.5 text-sm">
              <span className="min-w-0 flex-1">
                <strong className="font-medium">{s.from_name}</strong> paga{" "}
                <strong className="font-semibold tabular-nums">{formatBRL(s.amount)}</strong> para{" "}
                <strong className="font-medium">{s.to_name}</strong>
              </span>
              {canAct && (
                <SecondaryButton
                  disabled={pay.isPending}
                  onClick={async () => {
                    setError(null);
                    try {
                      await pay.mutateAsync({ from: s.from_participant, to: s.to_participant, amount: s.amount });
                    } catch (err) {
                      setError(message(err, "Não foi possível registrar o pagamento."));
                    }
                  }}
                >
                  Marcar como pago
                </SecondaryButton>
              )}
            </li>
          ))}
        </ul>
      )}
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
      <p className="mt-3 text-xs text-zinc-500">
        Famílias pagam e recebem por quem as representa. O acerto usa o menor número de transferências.
      </p>
    </Card>
  );
}

function ExpenseForm({ data, editing, onDone }: { data: SplitDetail; editing: Expense | null; onDone: () => void }) {
  const add = useSplitAction(data.id, (body: object) =>
    editing
      ? api<SplitDetail>(`/splits/${data.id}/expenses/${editing.id}`, { method: "PUT", json: body })
      : api<SplitDetail>(`/splits/${data.id}/expenses`, { method: "POST", json: body }),
  );
  const [description, setDescription] = useState(editing?.description ?? "");
  const [amount, setAmount] = useState(editing ? formatAmountInput(Number(editing.amount)) : "");
  const [date, setDate] = useState(editing?.date ?? todayISO());
  const [paidBy, setPaidBy] = useState(editing?.paid_by ?? data.my_participant_id ?? "");
  const [excluded, setExcluded] = useState<Set<string>>(
    new Set(editing && !editing.split_all ? data.participants.filter((p) => !editing.among.includes(p.id)).map((p) => p.id) : []),
  );
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const value = parseAmount(amount);
    if (!description.trim()) return setError("Descreva a despesa.");
    if (!value || value <= 0) return setError("Informe um valor maior que zero.");
    const among = data.participants.filter((p) => !excluded.has(p.id)).map((p) => p.id);
    if (!among.length) return setError("Escolha ao menos uma parte para dividir.");
    try {
      await add.mutateAsync({
        description: description.trim(),
        amount: value.toFixed(2),
        date,
        paid_by: paidBy || null,
        among: among.length === data.participants.length ? null : among,
      });
      setDescription("");
      setAmount("");
      setExcluded(new Set());
      onDone();
    } catch (err) {
      setError(message(err, editing ? "Não foi possível salvar a despesa." : "Não foi possível lançar a despesa."));
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">{editing ? "Editar despesa" : "Lançar despesa"}</h2>
      <form onSubmit={onSubmit} className="mt-3 space-y-3">
        <Field id="exp-desc" label="Descrição" placeholder="Mercado, pousada, gasolina…" value={description}
          onChange={(e) => setDescription(e.target.value)} maxLength={120} />
        <div className="grid grid-cols-2 gap-3">
          <Field id="exp-amount" label="Valor (R$)" inputMode="decimal" placeholder="0,00" value={amount}
            onChange={(e) => setAmount(e.target.value)}
            onBlur={() => { const v = parseAmount(amount); if (v) setAmount(formatAmountInput(v)); }} />
          <Field id="exp-date" label="Data" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </div>
        <SelectField id="exp-paid" label="Quem pagou" value={paidBy} onChange={(e) => setPaidBy(e.target.value)}>
          {data.participants.map((p) => (
            <option key={p.id} value={p.id}>{p.name}{p.is_me ? " (você)" : ""}</option>
          ))}
        </SelectField>
        <fieldset className="space-y-1.5">
          <legend className="text-sm font-medium text-zinc-700">Dividir entre</legend>
          {data.participants.map((p) => (
            <label key={p.id} className="flex items-center gap-2 text-sm text-zinc-700">
              <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={!excluded.has(p.id)}
                onChange={() => setExcluded((prev) => {
                  const next = new Set(prev);
                  if (next.has(p.id)) next.delete(p.id); else next.add(p.id);
                  return next;
                })} />
              <span className="min-w-0 truncate">{p.name}</span>
              {p.weight > 1 && <span className="text-xs text-zinc-400">conta como {p.weight}</span>}
            </label>
          ))}
        </fieldset>
        {excluded.size === 0 && (
          <p className="text-xs text-zinc-500">Com todos marcados, quem entrar depois também divide esta despesa.</p>
        )}
        {error && <Alert>{error}</Alert>}
        <div className="flex gap-2">
          <Button type="submit" loading={add.isPending} className="flex-1">{editing ? "Salvar" : "Lançar"}</Button>
          {editing && <SecondaryButton type="button" onClick={onDone}>Cancelar</SecondaryButton>}
        </div>
      </form>
    </Card>
  );
}

function ExpensesCard({ data, onEdit }: { data: SplitDetail; onEdit: (expense: Expense) => void }) {
  const remove = useSplitAction(data.id, (expenseId: string) =>
    api<SplitDetail>(`/splits/${data.id}/expenses/${expenseId}`, { method: "DELETE" }),
  );
  const [confirm, setConfirm] = useState<string | null>(null);
  return (
    <Card>
      <h2 className="text-base font-semibold">Despesas</h2>
      {data.expenses.length === 0 ? (
        <p className="mt-3 text-sm text-zinc-500">Nenhuma despesa lançada.</p>
      ) : (
        <ul className="mt-3 divide-y divide-zinc-100">
          {data.expenses.map((e) => (
            <li key={e.id} className="flex items-start gap-3 py-2.5">
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-zinc-900">{e.description}</p>
                <p className="text-xs text-zinc-500">
                  {formatShortDate(e.date)} · {e.paid_by_name} pagou
                  {!e.split_all && ` · só entre ${e.among.map((id) => data.participants.find((p) => p.id === id)?.name ?? "?").join(", ")}`}
                  {e.created_by_name && ` · lançada por ${e.created_by_name}`}
                </p>
              </div>
              <div className="shrink-0 text-right">
                <p className="text-sm font-semibold tabular-nums">{formatBRL(e.amount)}</p>
                {e.can_delete && (confirm === e.id ? (
                  <button type="button" className="text-xs font-medium text-red-600"
                    onClick={() => remove.mutate(e.id)} disabled={remove.isPending}>
                    Confirmar exclusão
                  </button>
                ) : (
                  <span className="flex justify-end gap-3">
                    <button type="button" className="text-xs text-zinc-500 hover:text-brand-700" onClick={() => onEdit(e)}>
                      Editar
                    </button>
                    <button type="button" className="text-xs text-zinc-400 hover:text-red-600" onClick={() => setConfirm(e.id)}>
                      Excluir
                    </button>
                  </span>
                ))}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function PaymentsCard({ data }: { data: SplitDetail }) {
  const remove = useSplitAction(data.id, (paymentId: string) =>
    api<SplitDetail>(`/splits/${data.id}/payments/${paymentId}`, { method: "DELETE" }),
  );
  const add = useSplitAction(data.id, (body: object) =>
    api<SplitDetail>(`/splits/${data.id}/payments`, { method: "POST", json: body }),
  );
  const [showForm, setShowForm] = useState(false);
  const [from, setFrom] = useState(data.my_participant_id ?? data.participants[0]?.id ?? "");
  const [to, setTo] = useState(data.participants.find((p) => p.id !== from)?.id ?? "");
  const [amount, setAmount] = useState("");
  const [error, setError] = useState<string | null>(null);
  const canAdd = data.status === "open" && data.my_participant_id !== null && data.participants.length > 1;

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const value = parseAmount(amount);
    if (!value || value <= 0) return setError("Informe um valor maior que zero.");
    try {
      await add.mutateAsync({ from_participant: from, to_participant: to, amount: value.toFixed(2), date: todayISO() });
      setAmount("");
      setShowForm(false);
    } catch (err) {
      setError(message(err, "Não foi possível registrar o pagamento."));
    }
  }

  if (!data.payments.length && !canAdd) return null;
  return (
    <Card>
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-semibold">Pagamentos entre vocês</h2>
        {canAdd && !showForm && (
          <button type="button" className="text-sm font-medium text-brand-600" onClick={() => setShowForm(true)}>
            Registrar
          </button>
        )}
      </div>
      {showForm && (
        <form onSubmit={onSubmit} className="mt-3 space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <SelectField id="pay-from" label="Quem pagou" value={from} onChange={(e) => setFrom(e.target.value)}>
              {data.participants.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </SelectField>
            <SelectField id="pay-to" label="Para quem" value={to} onChange={(e) => setTo(e.target.value)}>
              {data.participants.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </SelectField>
          </div>
          <Field id="pay-amount" label="Valor (R$)" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} />
          {error && <Alert>{error}</Alert>}
          <div className="flex gap-2">
            <Button type="submit" loading={add.isPending}>Salvar</Button>
            <SecondaryButton type="button" onClick={() => setShowForm(false)}>Cancelar</SecondaryButton>
          </div>
        </form>
      )}
      {data.payments.length > 0 && (
        <ul className="mt-3 divide-y divide-zinc-100">
          {data.payments.map((p) => (
            <li key={p.id} className="flex items-center gap-3 py-2.5 text-sm">
              <span className="min-w-0 flex-1 truncate">
                {p.from_name} → {p.to_name}
                <span className="block text-xs text-zinc-500">{formatShortDate(p.date)}</span>
              </span>
              <span className="shrink-0 font-semibold tabular-nums">{formatBRL(p.amount)}</span>
              {p.can_delete && (
                <button type="button" className="shrink-0 text-xs text-zinc-400 hover:text-red-600"
                  onClick={() => remove.mutate(p.id)} disabled={remove.isPending} aria-label="Desfazer pagamento">
                  Desfazer
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function ParticipantsCard({ data }: { data: SplitDetail }) {
  const router = useRouter();
  const { user } = useAuth();
  const [editing, setEditing] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const remove = useSplitAction(data.id, (pid: string) =>
    api<void>(`/splits/${data.id}/participants/${pid}`, { method: "DELETE" }),
  );
  const open = data.status === "open";

  return (
    <Card>
      <h2 className="text-base font-semibold">Participantes</h2>
      <ul className="mt-3 space-y-3">
        {data.participants.map((p) => {
          const mine = p.user_id !== null && p.user_id === user?.id;
          return (
            <li key={p.id} className="text-sm">
              <div className="flex items-center gap-2">
                <span className="min-w-0 flex-1 truncate font-medium text-zinc-900">{p.name}</span>
                {open && mine && editing !== p.id && (
                  <button type="button" className="text-xs text-brand-600" onClick={() => setEditing(p.id)}>
                    {p.household ? "Quem participa" : "Acompanhantes"}
                  </button>
                )}
                {open && (data.is_owner || mine) && !(data.is_owner && mine) && (
                  <button
                    type="button"
                    className="text-xs text-zinc-400 hover:text-red-600"
                    onClick={async () => {
                      setError(null);
                      try {
                        await remove.mutateAsync(p.id);
                        if (mine) router.replace("/divisoes");
                      } catch (err) {
                        setError(message(err, "Não foi possível remover."));
                      }
                    }}
                  >
                    {mine ? "Sair" : "Remover"}
                  </button>
                )}
              </div>
              {(p.household || p.weight > 1) && (
                <p className="text-xs text-zinc-500">
                  {p.household ? "Família" : `${p.weight} pessoas`} · {p.members.map((m) => m.name).join(", ")}
                </p>
              )}
              {editing === p.id && <HouseholdEditor data={data} participantId={p.id} onDone={() => setEditing(null)} />}
            </li>
          );
        })}
      </ul>
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
    </Card>
  );
}

function HouseholdEditor({ data, participantId, onDone }: { data: SplitDetail; participantId: string; onDone: () => void }) {
  const part = data.participants.find((p) => p.id === participantId)!;
  const options = useSplitJoinOptions(part.household);
  const family = options.data?.find((o) => o.workspace_id === part.household_workspace_id);
  const [chosen, setChosen] = useState<Set<string>>(
    new Set(part.members.filter((m) => m.user_id).map((m) => m.user_id as string)),
  );
  const [companions, setCompanions] = useState<string[]>(part.members.filter((m) => !m.user_id).map((m) => m.name));
  const [error, setError] = useState<string | null>(null);
  const save = useSplitAction(data.id, (body: object) =>
    api<SplitDetail>(`/splits/${data.id}/participants/${participantId}`, { method: "PATCH", json: body }),
  );
  if (part.household && !family) return <p className="mt-2 text-xs text-zinc-500">Carregando família…</p>;
  return (
    <div className="mt-2 space-y-3 rounded-xl bg-zinc-50 p-3">
      {family && (
        <div className="space-y-1.5">
          {family.members.map((m) => (
            <label key={m.user_id} className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={chosen.has(m.user_id ?? "")}
                disabled={m.user_id === part.user_id}
                onChange={() => setChosen((prev) => {
                  const next = new Set(prev);
                  const key = m.user_id ?? "";
                  if (next.has(key)) next.delete(key); else next.add(key);
                  return next;
                })} />
              {m.name}
            </label>
          ))}
        </div>
      )}
      <CompanionsInput value={companions} onChange={setCompanions} />
      {error && <Alert>{error}</Alert>}
      <div className="flex gap-2 pt-1">
        <Button type="button" loading={save.isPending} onClick={async () => {
          setError(null);
          try {
            await save.mutateAsync({ member_ids: family ? [...chosen].filter(Boolean) : null, companions });
            onDone();
          } catch (err) {
            setError(message(err, "Não foi possível salvar."));
          }
        }}>Salvar</Button>
        <SecondaryButton type="button" onClick={onDone}>Cancelar</SecondaryButton>
      </div>
    </div>
  );
}

function InviteCard({ id }: { id: string }) {
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function generate() {
    setLoading(true);
    setError(null);
    try {
      const invite = await api<{ token: string; url: string }>(`/splits/${id}/invites`, { method: "POST" });
      setLink(`${window.location.origin}/divisao/convite/${invite.token}`);
    } catch (err) {
      setError(message(err, "Não foi possível gerar o convite."));
    } finally {
      setLoading(false);
    }
  }

  async function copy() {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      /* sem permissão: o link continua visível para copiar à mão */
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Convidar amigos</h2>
      <p className="mt-1 text-xs text-zinc-500">
        O link vale por 14 dias e pode ser usado por várias pessoas. Quem entrar vê só esta divisão — nunca as
        suas finanças ou o seu workspace.
      </p>
      {link ? (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <input readOnly value={link} onFocus={(e) => e.target.select()}
            className="min-w-0 flex-1 rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-xs text-zinc-700" />
          <SecondaryButton onClick={copy}>{copied ? "Copiado!" : "Copiar"}</SecondaryButton>
        </div>
      ) : (
        <SecondaryButton className="mt-3" onClick={generate} disabled={loading}>
          {loading ? "Gerando…" : "Gerar link de convite"}
        </SecondaryButton>
      )}
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
    </Card>
  );
}

function OwnerCard({ data }: { data: SplitDetail }) {
  const router = useRouter();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const toggle = useSplitAction(data.id, (status: "open" | "closed") =>
    api<SplitDetail>(`/splits/${data.id}`, { method: "PATCH", json: { status } }),
  );
  const open = data.status === "open";
  return (
    <Card>
      <h2 className="text-base font-semibold">Gerenciar</h2>
      <div className="mt-3 flex flex-wrap gap-2">
        <SecondaryButton onClick={() => toggle.mutate(open ? "closed" : "open")} disabled={toggle.isPending}>
          {open ? "Encerrar divisão" : "Reabrir divisão"}
        </SecondaryButton>
        {confirmDelete ? (
          <button type="button" className="rounded-xl bg-red-600 px-3.5 py-2 text-sm font-semibold text-white"
            onClick={async () => {
              await api<void>(`/splits/${data.id}`, { method: "DELETE" });
              router.replace("/divisoes");
            }}>
            Excluir de vez
          </button>
        ) : (
          <button type="button" className="px-2 text-sm text-zinc-500 hover:text-red-600" onClick={() => setConfirmDelete(true)}>
            Excluir
          </button>
        )}
      </div>
      <p className="mt-2 text-xs text-zinc-500">Encerrada, ninguém lança nem entra mais; dá para reabrir depois.</p>
    </Card>
  );
}
