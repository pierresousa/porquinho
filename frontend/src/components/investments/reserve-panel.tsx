"use client";

import { useState, type FormEvent } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Alert, Button, Card, Field, Segmented, SecondaryButton } from "@/components/ui";
import { ApiError } from "@/lib/api";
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
import { useAddReserveMovement, useDeleteReserveMovement, useReserve, useUpdateReserve } from "@/lib/queries";
import type { Reserve } from "@/lib/types";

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

function MovementForm() {
  const add = useAddReserveMovement();
  const [kind, setKind] = useState<"deposit" | "withdraw">("deposit");
  const [amount, setAmount] = useState("");
  const [date, setDate] = useState(todayISO());
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const value = parseAmount(amount);
    if (!value || value <= 0) {
      setError("Informe o valor.");
      return;
    }
    try {
      await add.mutateAsync({ kind, amount: value.toFixed(2), date: date || null, note: note.trim() || null });
      setAmount("");
      setNote("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível registrar.");
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Registrar movimentação</h2>
      <form onSubmit={onSubmit} className="mt-3 space-y-3" noValidate>
        {error && <Alert>{error}</Alert>}
        <Segmented<"deposit" | "withdraw">
          label="Tipo"
          value={kind}
          onChange={setKind}
          options={[
            { value: "deposit", label: "Aporte" },
            { value: "withdraw", label: "Resgate" },
          ]}
        />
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
        <Field
          id="mv-note"
          label="Observação (opcional)"
          maxLength={200}
          placeholder={kind === "deposit" ? "Ex.: CDB liquidez diária" : "Ex.: conserto do carro"}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
        <Button type="submit" loading={add.isPending} className="w-full sm:w-auto">
          {kind === "deposit" ? "Registrar aporte" : "Registrar resgate"}
        </Button>
        <p className="text-xs text-zinc-500">
          Registre aqui o dinheiro que você separa para emergências (poupança, CDB de liquidez diária, caixinha…).
          Isso não cria lançamentos no seu extrato.
        </p>
      </form>
    </Card>
  );
}

export function ReservePanel() {
  const reserve = useReserve();
  const remove = useDeleteReserveMovement();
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

      <MovementForm />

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

      {data.movements.length > 0 && (
        <Card className="lg:col-span-2">
          <h2 className="text-base font-semibold">Movimentações</h2>
          {error && (
            <div className="mt-2">
              <Alert>{error}</Alert>
            </div>
          )}
          <ul className="mt-2 divide-y divide-zinc-100">
            {data.movements.map((m) => (
              <li key={m.id} className="flex items-center gap-3 py-2.5">
                <span className="w-12 shrink-0 text-xs text-zinc-500">{formatShortDate(m.date)}</span>
                <span className="min-w-0 flex-1 truncate text-sm">
                  {Number(m.amount) > 0 ? "Aporte" : "Resgate"}
                  {m.note ? ` · ${m.note}` : ""}
                  {m.created_by ? <span className="text-xs text-zinc-400"> · {m.created_by.split(" ")[0]}</span> : null}
                </span>
                <span className={`text-sm font-semibold ${Number(m.amount) > 0 ? "text-emerald-700" : "text-zinc-900"}`}>
                  {formatBRL(m.amount)}
                </span>
                <button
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
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
