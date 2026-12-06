"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, SecondaryButton } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatAmountInput, formatBRL, formatMonthShort, formatShortDate, parseAmount } from "@/lib/format";
import {
  useArchiveEnvelope,
  usePurgeEnvelope,
  useCategories,
  useDeleteEnvelopeMove,
  useEnvelopeMove,
  useEnvelopes,
  useSaveEnvelope,
} from "@/lib/queries";
import type { Envelope, EnvelopeMove } from "@/lib/types";
import { HelpLink } from "@/components/help/help-link";

function errorText(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback;
}

function EnvelopeForm({ envelope, taken, onDone }: { envelope?: Envelope; taken: Set<string>; onDone: () => void }) {
  const categories = useCategories();
  const save = useSaveEnvelope();
  const [name, setName] = useState(envelope?.name ?? "");
  const [icon, setIcon] = useState(envelope?.icon ?? "");
  const [target, setTarget] = useState(envelope?.target_amount ? formatAmountInput(Number(envelope.target_amount)) : "");
  const [monthly, setMonthly] = useState(envelope?.monthly_amount ? formatAmountInput(Number(envelope.monthly_amount)) : "");
  const [until, setUntil] = useState(envelope?.target_date ? envelope.target_date.slice(0, 7) : "");
  const [selected, setSelected] = useState<string[]>(envelope?.categories.map((c) => c.id) ?? []);
  const [error, setError] = useState<string | null>(null);

  const options = (categories.data ?? []).filter((c) => c.kind === "expense" && c.name !== "Caixinhas");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const t = parseAmount(target);
    const m = parseAmount(monthly);
    try {
      await save.mutateAsync({
        id: envelope?.id,
        name: name.trim(),
        icon: icon.trim() || null,
        target_amount: t ? t.toFixed(2) : envelope ? "0" : null,
        monthly_amount: m ? m.toFixed(2) : envelope ? "0" : null,
        target_date: t && until ? `${until}-01` : null,
        category_ids: selected,
      });
      onDone();
    } catch (err) {
      setError(errorText(err, "Não foi possível salvar a caixinha."));
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      {error && <Alert>{error}</Alert>}
      <div className="grid grid-cols-[4.5rem_1fr] gap-2">
        <Field id={`env-icon-${envelope?.id ?? "new"}`} label="Ícone" maxLength={4} placeholder="🏠" value={icon}
          onChange={(e) => setIcon(e.target.value)} />
        <Field id={`env-name-${envelope?.id ?? "new"}`} label="Nome" required maxLength={60}
          placeholder="Manutenção da casa" value={name} onChange={(e) => setName(e.target.value)} />
      </div>
      <div className="grid grid-cols-2 gap-2">
        <Field id={`env-target-${envelope?.id ?? "new"}`} label="Valor alvo (R$)" inputMode="decimal"
          placeholder="Opcional" value={target} onChange={(e) => setTarget(e.target.value)} />
        <Field id={`env-monthly-${envelope?.id ?? "new"}`} label="Guardar por mês (R$)" inputMode="decimal"
          placeholder="Opcional" value={monthly} onChange={(e) => setMonthly(e.target.value)} />
      </div>
      {parseAmount(target) ? (
        <Field id={`env-until-${envelope?.id ?? "new"}`} label="Juntar até (opcional)" type="month" value={until}
          min={new Date().toISOString().slice(0, 7)} onChange={(e) => setUntil(e.target.value)}
          hint="Com uma data, o Porquinho calcula quanto guardar por mês para chegar no valor alvo." />
      ) : null}
      <fieldset>
        <legend className="text-sm font-medium text-zinc-700">Gastos destas categorias saem da caixinha</legend>
        <p className="text-xs text-zinc-500">
          Eles deixam de contar no mês. Dá para mudar lançamento por lançamento no Extrato.
        </p>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {options.map((c) => {
            const on = selected.includes(c.id);
            const busy = !on && taken.has(c.id);
            return (
              <button key={c.id} type="button" disabled={busy} aria-pressed={on}
                title={busy ? "Já é de outra caixinha" : undefined}
                onClick={() => setSelected(on ? selected.filter((x) => x !== c.id) : [...selected, c.id])}
                className={`rounded-full px-2.5 py-1 text-xs ${on ? "bg-brand-600 text-white" : busy
                  ? "bg-zinc-50 text-zinc-300" : "bg-zinc-100 text-zinc-700 hover:bg-zinc-200"}`}>
                {c.icon ? `${c.icon} ` : ""}{c.name}
              </button>
            );
          })}
        </div>
      </fieldset>
      <div className="flex gap-2">
        <Button type="submit" loading={save.isPending}>{envelope ? "Salvar" : "Criar caixinha"}</Button>
        <SecondaryButton type="button" onClick={onDone}>Cancelar</SecondaryButton>
      </div>
    </form>
  );
}

function todayISO() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Guardar/retirar (novo) ou corrigir um já feito: valor, dia (padrão: hoje) e observação. */
function MoveForm({ envelope, action, move: existing, onDone }: {
  envelope: Envelope;
  action: "deposit" | "withdraw";
  move?: EnvelopeMove;
  onDone: () => void;
}) {
  const move = useEnvelopeMove();
  const remove = useDeleteEnvelopeMove();
  const suggested = existing
    ? formatAmountInput(Math.abs(Number(existing.amount)))
    : action === "deposit" && Number(envelope.missing_this_month) > 0
      ? formatAmountInput(Number(envelope.missing_this_month)) : "";
  const [amount, setAmount] = useState(suggested);
  const [date, setDate] = useState(existing?.date ?? todayISO());
  const [note, setNote] = useState(existing?.note ?? "");
  const [error, setError] = useState<string | null>(null);
  const key = existing?.id ?? `${envelope.id}-${action}`;

  async function submit(e: FormEvent) {
    e.preventDefault();
    const value = parseAmount(amount);
    if (!value || value <= 0) return setError("Informe um valor.");
    if (!date) return setError("Informe o dia.");
    try {
      await move.mutateAsync({ id: envelope.id, action, moveId: existing?.id, amount: value.toFixed(2), date, note: note.trim() });
      onDone();
    } catch (err) {
      setError(errorText(err, "Não foi possível salvar."));
    }
  }

  return (
    <form onSubmit={submit} className="mt-3 space-y-2 rounded-xl bg-zinc-50 p-3">
      {existing && (
        <p className="text-sm font-medium">{action === "deposit" ? "Corrigir o que guardou" : "Corrigir a retirada"}</p>
      )}
      {error && <Alert>{error}</Alert>}
      <div className="grid grid-cols-2 gap-2">
        <Field id={`env-amount-${key}`} label={action === "deposit" ? "Quanto guardou (R$)" : "Quanto tirou (R$)"}
          inputMode="decimal" autoFocus value={amount} onChange={(e) => setAmount(e.target.value)} />
        <Field id={`env-date-${key}`} label="Dia" type="date" required value={date} max={todayISO()}
          onChange={(e) => setDate(e.target.value)} />
      </div>
      <Field id={`env-note-${key}`} label="Observação (opcional)" maxLength={120} value={note}
        onChange={(e) => setNote(e.target.value)}
        hint={action === "deposit"
          ? "Conta como despesa do mês desse dia (categoria Caixinhas)."
          : "Volta para o mês desse dia, como um estorno na categoria Caixinhas."} />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" loading={move.isPending}>
          {existing ? "Salvar" : action === "deposit" ? "Guardar" : "Retirar"}
        </Button>
        <SecondaryButton type="button" onClick={onDone}>Cancelar</SecondaryButton>
        {existing && (
          <button type="button" disabled={remove.isPending}
            onClick={async () => { await remove.mutateAsync({ id: envelope.id, moveId: existing.id }); onDone(); }}
            className="ml-auto text-sm font-medium text-rose-700">
            Apagar
          </button>
        )}
      </div>
    </form>
  );
}

function EnvelopeCard({ envelope, taken }: { envelope: Envelope; taken: Set<string> }) {
  const archive = useArchiveEnvelope();
  const purge = usePurgeEnvelope();
  const [mode, setMode] = useState<"idle" | "deposit" | "withdraw" | "edit" | "close" | "purge">("idle");
  const [editing, setEditing] = useState<EnvelopeMove | null>(null);
  const balance = Number(envelope.balance);
  const pct = envelope.progress !== null ? Math.max(0, Math.min(100, Math.round(Number(envelope.progress) * 100))) : null;

  if (mode === "edit") {
    return <Card><EnvelopeForm envelope={envelope} taken={taken} onDone={() => setMode("idle")} /></Card>;
  }

  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="truncate text-base font-semibold">{envelope.icon ? `${envelope.icon} ` : ""}{envelope.name}</h3>
          <p className="text-xs text-zinc-500">
            {envelope.categories.length
              ? `Paga: ${envelope.categories.map((c) => c.name).join(", ")}`
              : "Sem categorias: escolha no Extrato quais gastos saem dela"}
          </p>
        </div>
        <button type="button" onClick={() => setMode("edit")} className="shrink-0 text-xs font-medium text-brand-600">Editar</button>
      </div>

      <p className={`mt-3 text-2xl font-semibold tabular-nums ${balance < 0 ? "text-rose-600" : "text-zinc-900"}`}>
        {formatBRL(envelope.balance)}
      </p>
      {envelope.target_amount && (
        <>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-zinc-100" role="img"
            aria-label={`${pct}% do alvo de ${formatBRL(envelope.target_amount)}`}>
            <div className="h-full rounded-full bg-brand-500" style={{ width: `${pct}%` }} />
          </div>
          <p className="mt-1 text-xs text-zinc-500">{pct}% do alvo de {formatBRL(envelope.target_amount)}</p>
          {envelope.target_date && envelope.needed_per_month && (
            <p className="mt-1 text-xs text-zinc-600">
              {Number(envelope.needed_per_month) > 0 ? (
                <>
                  Para chegar até {formatMonthShort(envelope.target_date.slice(0, 7))}: guarde{" "}
                  <strong className="font-semibold">{formatBRL(envelope.needed_per_month)}</strong> por mês
                  {envelope.months_left ? ` (${envelope.months_left} ${envelope.months_left === 1 ? "mês" : "meses"})` : ""}.
                </>
              ) : (
                <>Alvo alcançado antes de {formatMonthShort(envelope.target_date.slice(0, 7))}.</>
              )}
              {envelope.on_track === false && envelope.monthly_amount && (
                <span className="block text-amber-700">
                  Os {formatBRL(envelope.monthly_amount)} por mês que você definiu não chegam lá a tempo.
                </span>
              )}
            </p>
          )}
        </>
      )}
      {balance < 0 && (
        <p className="mt-1 text-xs text-rose-700">Gastou {formatBRL(Math.abs(balance))} a mais do que tinha guardado.</p>
      )}

      <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
        <div>
          <dt className="text-zinc-500">Guardado este mês</dt>
          <dd className="font-semibold tabular-nums">{formatBRL(envelope.deposited_this_month)}
            {(envelope.monthly_amount || envelope.needed_per_month) && (
              <span className="font-normal text-zinc-500"> de {formatBRL((envelope.monthly_amount || envelope.needed_per_month)!)}</span>
            )}
          </dd>
        </div>
        <div>
          <dt className="text-zinc-500">Pago por ela este mês</dt>
          <dd className="font-semibold tabular-nums">{formatBRL(envelope.spent_this_month)}</dd>
        </div>
      </dl>

      {editing ? (
        <MoveForm key={editing.id} envelope={envelope} action={editing.kind === "withdraw" ? "withdraw" : "deposit"}
          move={editing} onDone={() => setEditing(null)} />
      ) : mode === "deposit" || mode === "withdraw" ? (
        <MoveForm envelope={envelope} action={mode} onDone={() => setMode("idle")} />
      ) : mode === "purge" ? (
        <div className="mt-3 space-y-2 rounded-xl bg-rose-50 p-3 text-sm text-rose-900">
          <p>
            Excluir de vez? Tudo o que foi guardado e retirado nela é apagado e sai dos meses. Os gastos que ela pagou
            voltam a contar como despesas normais. Não dá para desfazer.
          </p>
          <div className="flex gap-2">
            <Button type="button" className="bg-rose-600 hover:bg-rose-700" loading={purge.isPending}
              onClick={() => purge.mutate(envelope.id)}>Excluir</Button>
            <SecondaryButton type="button" onClick={() => setMode("idle")}>Cancelar</SecondaryButton>
          </div>
        </div>
      ) : mode === "close" ? (
        <div className="mt-3 space-y-2 rounded-xl bg-rose-50 p-3 text-sm text-rose-900">
          <p>
            Encerrar a caixinha?{" "}
            {balance > 0 ? `Os ${formatBRL(balance)} guardados voltam para o mês.` : ""} Os gastos que ela já pagou
            continuam fora dos meses deles, e o histórico fica guardado.
          </p>
          <p className="text-xs">
            Criou por engano?{" "}
            <button type="button" className="font-medium underline" onClick={() => setMode("purge")}>Excluir de vez</button>
          </p>
          <div className="flex gap-2">
            <Button type="button" loading={archive.isPending} onClick={() => archive.mutate(envelope.id)}>Encerrar</Button>
            <SecondaryButton type="button" onClick={() => setMode("idle")}>Cancelar</SecondaryButton>
          </div>
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap gap-2">
          <Button type="button" onClick={() => setMode("deposit")}>Guardar</Button>
          <SecondaryButton type="button" onClick={() => setMode("withdraw")}>Retirar</SecondaryButton>
          <button type="button" onClick={() => setMode("close")} className="ml-auto text-xs text-zinc-500 hover:text-rose-700">
            Encerrar ou excluir
          </button>
        </div>
      )}

      {envelope.recent.length > 0 && (
        <ul className="mt-4 divide-y divide-zinc-100 border-t border-zinc-100 text-xs">
          {envelope.recent.map((m) => {
            const label = m.kind === "deposit" ? "Guardou" : m.kind === "withdraw" ? "Retirou" : m.description;
            const value = (
              <span className={`shrink-0 tabular-nums ${Number(m.amount) < 0 ? "text-rose-700" : "text-emerald-700"}`}>
                {Number(m.amount) > 0 ? "+" : "−"}{formatBRL(Math.abs(Number(m.amount)))}
              </span>
            );
            return (
              <li key={m.id}>
                {m.kind === "spend" ? (
                  <div className="flex items-baseline justify-between gap-2 py-1.5">
                    <span className="min-w-0 truncate text-zinc-600">{formatShortDate(m.date)} · {label}</span>
                    {value}
                  </div>
                ) : (
                  <button type="button" onClick={() => { setMode("idle"); setEditing(m); }}
                    aria-label={`Corrigir: ${label} em ${formatShortDate(m.date)}`}
                    className="flex w-full items-baseline justify-between gap-2 py-1.5 text-left hover:bg-zinc-50">
                    <span className="min-w-0 truncate text-zinc-600">
                      {formatShortDate(m.date)} · {label}{m.note ? ` · ${m.note}` : ""}
                      <span className="ml-1 text-brand-600">editar</span>
                    </span>
                    {value}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

/** Caixinhas: dinheiro separado aos poucos para gastos que vão acontecer (casa, carro, presentes…). */
export function EnvelopesPanel() {
  const { data, isLoading } = useEnvelopes();
  const [creating, setCreating] = useState(false);
  if (isLoading || !data) return <div className="h-40 animate-pulse rounded-2xl bg-zinc-100" />;

  const takenBy = (except?: string) =>
    new Set(data.envelopes.filter((e) => e.id !== except).flatMap((e) => e.categories.map((c) => c.id)));

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold">Caixinhas</h2>
            <p className="mt-0.5 max-w-xl text-sm text-zinc-500">
              Separe aos poucos o dinheiro de gastos que vão acontecer. Guardar conta como despesa do mês; quando o
              gasto chega, ele sai da caixinha e não bagunça o mês. O dinheiro continua nas suas contas.
            </p>
            <div className="mt-1"><HelpLink topic="caixinhas" /></div>
          </div>
          {!creating && <Button type="button" onClick={() => setCreating(true)}>Nova caixinha</Button>}
        </div>
        {data.envelopes.length > 0 && (
          <p className="mt-3 text-sm text-zinc-700">
            Total nas caixinhas: <strong className="tabular-nums">{formatBRL(data.total_balance)}</strong>
            {Number(data.missing_this_month) > 0 && (
              <> · falta guardar <strong className="tabular-nums">{formatBRL(data.missing_this_month)}</strong> este mês</>
            )}
          </p>
        )}
        {creating && (
          <div className="mt-4 border-t border-zinc-100 pt-4">
            <EnvelopeForm taken={takenBy()} onDone={() => setCreating(false)} />
          </div>
        )}
      </Card>

      {data.envelopes.length === 0 && !creating ? (
        <Card>
          <p className="text-sm text-zinc-600">
            Exemplo: &quot;Manutenção da casa&quot;, guardando R$ 200 por mês até R$ 3.000. Quando aparecer um conserto,
            ele sai da caixinha — se passar do que tinha guardado, ela fica negativa e os próximos meses cobrem.
          </p>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.envelopes.map((e) => <EnvelopeCard key={e.id} envelope={e} taken={takenBy(e.id)} />)}
        </div>
      )}
    </div>
  );
}
