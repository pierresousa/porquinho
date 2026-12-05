"use client";

import { useState, type FormEvent } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Alert, Button, Card, Field, Segmented, SecondaryButton } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import {
  formatAmountInput,
  formatBRL,
  formatCompactBRL,
  formatMonthShort,
  formatPercent,
  formatShortDate,
  parseAmount,
  todayISO,
} from "@/lib/format";
import {
  useAddReserveMovement,
  useGoals,
  useDeleteReserveMovement,
  useLinkReserve,
  useReserve,
  useReserveCandidates,
  useSetReserveBalance,
  useUpdateReserve,
} from "@/lib/queries";
import type { Reserve, ReserveMovement } from "@/lib/types";

const KIND_LABEL: Record<ReserveMovement["kind"], string> = {
  opening: "Saldo inicial",
  deposit: "Aporte",
  withdraw: "Resgate",
  yield: "Rendimento/ajuste",
};

const MONTH_OPTIONS = [3, 6, 9, 12];

function Settings({ reserve, onDone }: { reserve: Reserve; onDone: () => void }) {
  const update = useUpdateReserve();
  const [months, setMonths] = useState(String(reserve.target_months));
  const [fixed, setFixed] = useState(
    reserve.target_amount_override ? formatAmountInput(Number(reserve.target_amount_override)) : "",
  );
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const m = Number(months);
    if (!Number.isInteger(m) || m < 1 || m > 36) {
      setError("Use de 1 a 36 meses.");
      return;
    }
    const value = fixed.trim() ? parseAmount(fixed) : null;
    try {
      await update.mutateAsync({ target_months: m, target_amount_override: value ? value.toFixed(2) : null });
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-4 space-y-3 rounded-xl bg-zinc-50 p-3.5" noValidate>
      {error && <Alert>{error}</Alert>}
      <p className="text-sm text-zinc-600">Quantos meses de gastos a reserva deve cobrir?</p>
      <div className="flex flex-wrap gap-2">
        {MONTH_OPTIONS.map((m) => (
          <button
            key={m}
            type="button"
            onClick={() => setMonths(String(m))}
            className={`rounded-xl border px-3 py-1.5 text-sm ${
              months === String(m) ? "border-brand-400 bg-brand-50 font-semibold text-brand-700" : "border-zinc-200 bg-white"
            }`}
          >
            {m} meses
          </button>
        ))}
        <input
          aria-label="Outro número de meses"
          inputMode="numeric"
          value={months}
          onChange={(e) => setMonths(e.target.value.replace(/\D/g, ""))}
          className="w-20 rounded-xl border border-zinc-200 px-3 py-1.5 text-sm"
        />
      </div>
      <Field
        id="reserve-fixed"
        label="Ou um valor fixo (opcional)"
        inputMode="decimal"
        placeholder="Deixe vazio para usar os meses"
        value={fixed}
        onChange={(e) => setFixed(e.target.value)}
      />
      <div className="flex gap-2">
        <Button type="submit" loading={update.isPending}>
          Salvar meta
        </Button>
        <button type="button" onClick={onDone} className="px-3 text-sm text-zinc-500">
          Cancelar
        </button>
      </div>
    </form>
  );
}

type Mode = "deposit" | "withdraw" | "balance";

function HoldersCard({ data }: { data: Reserve }) {
  const max = Math.max(...data.holders.map((h) => Number(h.balance)), 1);
  return (
    <Card className="lg:col-span-2">
      <h2 className="text-base font-semibold">Quem guarda quanto</h2>
      <p className="mt-0.5 text-sm text-zinc-500">
        Cada pessoa informa o saldo e os aportes da própria parte. Todo mundo do grupo vê tudo.
      </p>
      {data.holders.length === 0 ? (
        <p className="mt-3 text-sm text-zinc-500">Ninguém informou a sua parte ainda.</p>
      ) : (
        <ul className="mt-3 space-y-3">
          {data.holders.map((h) => (
            <li key={h.user_id ?? h.name}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="min-w-0 truncate font-medium">
                  {h.name}
                  {h.is_me && <span className="ml-1.5 rounded bg-brand-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-brand-700">você</span>}
                </span>
                <span className="shrink-0 font-semibold">
                  {formatBRL(h.balance)}
                  {h.share && <span className="ml-1.5 text-xs font-normal text-zinc-500">{formatPercent(h.share)}</span>}
                </span>
              </div>
              <div className="mt-1 h-2 rounded-full bg-zinc-100">
                <div className="h-full rounded-full bg-[var(--chart-series-1)]" style={{ width: `${Math.max((Number(h.balance) / max) * 100, 1.5)}%` }} />
              </div>
              <p className="mt-0.5 text-xs text-zinc-500">
                guardou {formatBRL(h.saved)}
                {Number(h.yield_total) !== 0 && ` · rendimentos ${formatBRL(h.yield_total)}`}
                {h.last_update && ` · atualizado em ${formatShortDate(h.last_update)}`}
              </p>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function MovementForm({ empty, isGroup }: { empty: boolean; isGroup: boolean }) {
  const add = useAddReserveMovement();
  const setBalance = useSetReserveBalance();
  const goals = useGoals();
  const reserveGoals = (goals.data?.goals ?? []).filter((g) => g.in_reserve);
  const [goalId, setGoalId] = useState("");
  const [kind, setKind] = useState<Mode>(empty ? "balance" : "deposit");
  const [amount, setAmount] = useState("");
  const [date, setDate] = useState(todayISO());
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const value = parseAmount(amount);
    if (value === null || value < 0 || (value === 0 && kind !== "balance")) {
      setError("Informe o valor.");
      return;
    }
    try {
      if (kind === "balance") await setBalance.mutateAsync({ balance: value.toFixed(2), date: date || null });
      else await add.mutateAsync({
        kind, amount: value.toFixed(2), date: date || null, note: note.trim() || null, goal_id: goalId || null,
      });
      setAmount("");
      setNote("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível registrar.");
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">{empty ? "Quanto você já tem guardado?" : "Registrar movimentação"}</h2>
      {isGroup && (
        <p className="mt-0.5 text-xs text-zinc-500">Vale para a sua parte da reserva.</p>
      )}
      <form onSubmit={onSubmit} className="mt-3 space-y-3" noValidate>
        {error && <Alert>{error}</Alert>}
        <Segmented<Mode>
          label="Tipo"
          value={kind}
          onChange={setKind}
          options={[
            { value: "balance", label: empty ? "Saldo de hoje" : "Saldo atual" },
            { value: "deposit", label: "Aporte" },
            { value: "withdraw", label: "Resgate" },
          ]}
        />
        {kind === "balance" && (
          <p className="text-xs text-zinc-500">
            {empty
              ? "Informe quanto a reserva vale hoje. Aportes com data até hoje que você vincular depois já estão nesse valor e não somam de novo."
              : "Informe quanto a reserva vale agora (veja no app do banco). A diferença entra como rendimento; aportes com data anterior já estão nesse valor."}
          </p>
        )}
        <div className="grid grid-cols-2 gap-3">
          <Field
            id="mv-amount"
            label="Valor (R$)"
            inputMode="decimal"
            placeholder="0,00"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            onBlur={() => {
              const v = parseAmount(amount);
              if (v !== null) setAmount(formatAmountInput(v));
            }}
          />
          <Field id="mv-date" label="Data" type="date" max={todayISO()} value={date} onChange={(e) => setDate(e.target.value)} />
        </div>
        {kind !== "balance" && reserveGoals.length > 0 && (
          <label className="block text-sm font-medium text-zinc-700" htmlFor="mv-goal">
            Para qual objetivo?
            <select id="mv-goal" value={goalId} onChange={(e) => setGoalId(e.target.value)}
              className="mt-1 block w-full rounded-lg border border-zinc-200 bg-white px-3 py-2 text-sm font-normal">
              <option value="">Nenhum (emergência)</option>
              {reserveGoals.map((g) => (
                <option key={g.id} value={g.id}>{g.icon ? `${g.icon} ` : ""}{g.name}</option>
              ))}
            </select>
          </label>
        )}
        {kind !== "balance" && <Field
          id="mv-note"
          label="Observação (opcional)"
          maxLength={200}
          placeholder={kind === "deposit" ? "Ex.: CDB liquidez diária" : "Ex.: conserto do carro"}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />}
        <Button type="submit" loading={add.isPending || setBalance.isPending} className="w-full sm:w-auto">
          {kind === "deposit" ? "Registrar aporte" : kind === "withdraw" ? "Registrar resgate" : "Salvar saldo"}
        </Button>
        <p className="text-xs text-zinc-500">
          Registre aqui o dinheiro que você separa para emergências (poupança, CDB de liquidez diária, caixinha…).
          Isso não cria lançamentos no seu extrato — se a aplicação já aparece no extrato, use “Vincular do extrato”.
        </p>
      </form>
    </Card>
  );
}

function LinkCard() {
  const [open, setOpen] = useState(false);
  const [all, setAll] = useState(false);
  const [asTransfer, setAsTransfer] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const candidates = useReserveCandidates(open);
  const link = useLinkReserve();
  const list = candidates.data ?? [];
  const shown = all ? list : list.slice(0, 8);

  return (
    <Card className="lg:col-span-2">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-base font-semibold">Vincular do extrato</h2>
          <p className="mt-0.5 text-sm text-zinc-500">
            Use um lançamento já importado (ex.: “Aplicação RDB”, “Caixinha”) como aporte ou resgate.
          </p>
        </div>
        {!open && (
          <SecondaryButton type="button" onClick={() => setOpen(true)}>
            Escolher lançamento
          </SecondaryButton>
        )}
      </div>
      {open && (
        <div className="mt-3 space-y-3">
          <label className="flex items-start gap-2 text-sm text-zinc-700">
            <input type="checkbox" checked={asTransfer} onChange={(e) => setAsTransfer(e.target.checked)} className="mt-0.5 h-4 w-4 accent-brand-600" />
            <span>
              Tirar o lançamento das despesas e ganhos (vira investimento: aplicação ou resgate). Recomendado: guardar dinheiro não é gasto.
            </span>
          </label>
          {error && <Alert>{error}</Alert>}
          {candidates.isPending && <p className="text-sm text-zinc-500">Carregando lançamentos…</p>}
          {candidates.isSuccess && list.length === 0 && (
            <p className="text-sm text-zinc-500">Nenhum lançamento nos últimos 4 meses. Importe um extrato primeiro.</p>
          )}
          <ul className="divide-y divide-zinc-100">
            {shown.map((c) => (
              <li key={c.id} className="flex items-center gap-3 py-2">
                <span className="w-12 shrink-0 text-xs text-zinc-500">{formatShortDate(c.date)}</span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm">
                    {c.suggested && <span className="mr-1" title="Parece aplicação/resgate">✨</span>}
                    {c.description}
                  </span>
                  <span className="block truncate text-xs text-zinc-500">{c.account}</span>
                </span>
                <span className="shrink-0 text-sm font-medium">{formatBRL(c.amount)}</span>
                <button
                  type="button"
                  disabled={link.isPending}
                  onClick={async () => {
                    setError(null);
                    try {
                      await link.mutateAsync({ transaction_id: c.id, as_transfer: asTransfer });
                    } catch (err) {
                      setError(err instanceof ApiError ? err.message : "Não foi possível vincular.");
                    }
                  }}
                  className="shrink-0 rounded-lg border border-zinc-200 px-2.5 py-1 text-xs font-medium text-brand-700 hover:border-brand-300"
                >
                  {c.direction === "deposit" ? "Aporte" : "Resgate"}
                </button>
              </li>
            ))}
          </ul>
          <div className="flex gap-4 text-sm">
            {list.length > 8 && (
              <button type="button" className="font-medium text-brand-600" onClick={() => setAll(!all)}>
                {all ? "Mostrar menos" : `Ver todos (${list.length})`}
              </button>
            )}
            <button type="button" className="text-zinc-500" onClick={() => setOpen(false)}>
              Fechar
            </button>
          </div>
        </div>
      )}
    </Card>
  );
}

export function ReservePanel() {
  const reserve = useReserve();
  const remove = useDeleteReserveMovement();
  const { activeWorkspace } = useAuth();
  const isGroup = activeWorkspace?.type === "group";
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const data = reserve.data;

  if (reserve.isPending) return <div className="h-48 animate-pulse rounded-2xl bg-zinc-200/60" />;
  if (!data) return <Card><p className="text-sm text-red-600">Não foi possível carregar a reserva.</p></Card>;

  const progress = data.progress !== null ? Math.min(Number(data.progress), 1) : 0;
  const reached = data.status === "reached";
  const target = data.target_amount !== null ? Number(data.target_amount) : null;
  const history = data.history.map((h) => ({ label: formatMonthShort(h.month), balance: Number(h.balance) }));
  const hasHistory = history.some((h) => h.balance !== 0);

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card className="lg:col-span-2">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs font-medium text-zinc-500">Reserva de emergência</p>
            <p className="mt-1 text-3xl font-semibold tracking-tight">{formatBRL(data.balance)}</p>
            <p className="mt-1 text-sm text-zinc-500">
              {target !== null ? `de ${formatBRL(target)}` : "Meta ainda sem base de cálculo"}
              {data.months_covered !== null ? ` · cobre ${data.months_covered.replace(".", ",")} meses de gastos` : ""}
            </p>
            {Number(data.earmarked) > 0 && (
              <p className="mt-1 text-sm text-zinc-600">
                {formatBRL(data.free_balance)} livres para emergência ·{" "}
                {formatBRL(data.earmarked)} separados para{" "}
                {data.goals.map((g) => `${g.icon ? `${g.icon} ` : ""}${g.name} (${formatBRL(g.amount)})`).join(", ")}
              </p>
            )}
          </div>
          {!editing && (
            <SecondaryButton onClick={() => setEditing(true)} className="shrink-0">
              Ajustar meta
            </SecondaryButton>
          )}
        </div>

        {target !== null && (
          <>
            <div
              className="mt-4 h-3 overflow-hidden rounded-full bg-zinc-100"
              role="progressbar"
              aria-label="Progresso da reserva"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(progress * 100)}
            >
              <div
                className="h-full rounded-full transition-all"
                style={{ width: `${progress * 100}%`, backgroundColor: reached ? "var(--status-good)" : "var(--chart-series-1)" }}
              />
            </div>
            <p className="mt-2 flex items-center gap-2 text-sm">
              {reached ? (
                <>
                  <span
                    aria-hidden="true"
                    className="flex h-5 w-5 items-center justify-center rounded-full text-xs text-white"
                    style={{ backgroundColor: "var(--status-good)" }}
                  >
                    ✓
                  </span>
                  <strong>Meta atingida!</strong>
                </>
              ) : (
                <span className="text-zinc-600">
                  <strong className="text-zinc-900">{formatPercent(data.progress)}</strong> da meta · faltam{" "}
                  <strong className="text-zinc-900">{formatBRL(data.remaining ?? 0)}</strong>
                </span>
              )}
            </p>
          </>
        )}

        <p className="mt-3 text-xs text-zinc-500">
          {data.target_amount_override
            ? "Meta definida por valor fixo."
            : data.expense_months_used > 0
              ? `Meta = ${data.target_months} meses × gasto médio de ${formatBRL(data.monthly_expense)} (últimos ${data.expense_months_used} meses completos, com parcelas).`
              : `Meta = ${data.target_months} meses de gastos. Importe ou lance alguns meses de despesas para calcularmos o valor — ou defina um valor fixo.`}
        </p>

        {editing && <Settings reserve={data} onDone={() => setEditing(false)} />}
      </Card>

      {isGroup && <HoldersCard data={data} />}

      <MovementForm empty={isGroup ? !data.holders.some((h) => h.is_me) : data.movements.length === 0} isGroup={isGroup} />

      <Card>
        <h2 className="text-base font-semibold">Evolução (12 meses)</h2>
        {hasHistory ? (
          <div className="mt-4 h-52">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
                <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fill: "var(--chart-axis)", fontSize: 11 }} interval="preserveStartEnd" minTickGap={8} />
                <YAxis tickLine={false} axisLine={false} width={56} tick={{ fill: "var(--chart-axis)", fontSize: 11 }} tickFormatter={(v: number) => formatCompactBRL(v)} />
                {target !== null && <ReferenceLine y={target} stroke="var(--chart-neutral)" strokeDasharray="5 4" />}
                <Tooltip
                  formatter={(v) => [formatBRL(Number(v)), "Saldo"]}
                  contentStyle={{ borderRadius: 12, borderColor: "#e4e4e7", fontSize: 12 }}
                />
                <Line type="stepAfter" dataKey="balance" stroke="var(--chart-series-1)" strokeWidth={2} dot={false} activeDot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="py-8 text-center text-sm text-zinc-500">Registre o primeiro aporte para ver a evolução.</p>
        )}
        {hasHistory && target !== null && (
          <p className="mt-2 flex items-center gap-1.5 text-xs text-zinc-500">
            <span className="w-4 border-t-2 border-dashed" style={{ borderColor: "var(--chart-neutral)" }} aria-hidden="true" />
            Meta
          </p>
        )}
      </Card>

      <LinkCard />

      {data.movements.length > 0 && (
        <Card className="lg:col-span-2">
          <h2 className="text-base font-semibold">Movimentações</h2>
          <p className="mt-0.5 text-xs text-zinc-500">
            Você guardou {formatBRL(data.total_deposited)}
            {Number(data.total_yield) !== 0 && <> · rendimentos/ajustes {formatBRL(data.total_yield)}</>}
          </p>
          {error && (
            <div className="mt-2">
              <Alert>{error}</Alert>
            </div>
          )}
          <ul className="mt-2 divide-y divide-zinc-100">
            {data.movements.map((m) => (
              <li key={m.id} className="flex items-center gap-3 py-2.5">
                <span className="w-12 shrink-0 text-xs text-zinc-500">{formatShortDate(m.date)}</span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm">
                    {KIND_LABEL[m.kind] ?? (Number(m.amount) > 0 ? "Aporte" : "Resgate")}
                    {m.goal_name ? ` · 🎯 ${m.goal_name}` : m.note && !m.transaction ? ` · ${m.note}` : ""}
                    {isGroup && m.holder_name ? (
                      <span className="text-xs text-zinc-400"> · {m.holder_name.split(" ")[0]}</span>
                    ) : null}
                  </span>
                  {m.transaction && (
                    <span className="block truncate text-xs text-zinc-500">
                      🔗 {m.transaction.description} · {m.transaction.account}
                    </span>
                  )}
                  {m.snapshot_balance && (
                    <span className="block truncate text-xs text-zinc-500">Saldo informado: {formatBRL(m.snapshot_balance)}</span>
                  )}
                  {m.included_in && (
                    <span className="block truncate text-xs text-zinc-500">
                      Já contado no saldo informado em {formatShortDate(m.included_in)}
                    </span>
                  )}
                </span>
                <span
                  className={`text-sm font-semibold ${m.included_in ? "text-zinc-400" : Number(m.amount) > 0 ? "text-emerald-700" : "text-zinc-900"}`}
                >
                  {formatBRL(m.amount)}
                </span>
                {(m.mine || !m.holder_id) && <button
                  type="button"
                  aria-label="Excluir movimentação"
                  onClick={async () => {
                    setError(null);
                    try {
                      await remove.mutateAsync(m.id);
                    } catch (err) {
                      setError(err instanceof ApiError ? err.message : "Não foi possível excluir.");
                    }
                  }}
                  className="rounded-lg px-2 py-1 text-zinc-400 hover:bg-red-50 hover:text-red-600"
                >
                  ×
                </button>}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
