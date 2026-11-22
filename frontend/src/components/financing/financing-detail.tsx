"use client";

import { useState } from "react";

import { BalanceChart } from "@/components/financing/balance-chart";
import { Alert, Button, Card, Field, SecondaryButton, Segmented } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatAmountInput, formatBRL, formatPercent, parseAmount, todayISO } from "@/lib/format";
import {
  useAddExtra,
  useDeleteFinancing,
  useDeleteFinancingEntry,
  useFinancing,
  useSimulateExtra,
  useUpdateFinancing,
} from "@/lib/queries";
import type { ExtraMode, FinancingDetail as Detail, ScheduleRow } from "@/lib/types";

function date(iso: string | null) {
  if (!iso) return "—";
  const [y, m, d] = iso.split("-");
  return `${d}/${m}/${y}`;
}

function monthYear(iso: string | null) {
  if (!iso) return "—";
  const label = new Intl.DateTimeFormat("pt-BR", { month: "short", year: "numeric" }).format(
    new Date(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, 1),
  );
  return label.replace(".", "").replace(" de ", "/");
}

function Kpi({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div>
      <p className="text-xs text-zinc-500">{label}</p>
      <p className="text-base font-semibold text-zinc-900">{value}</p>
      {hint && <p className="text-xs text-zinc-500">{hint}</p>}
    </div>
  );
}

function ScheduleTable({ rows, onRemove }: { rows: ScheduleRow[]; onRemove?: (row: ScheduleRow) => void }) {
  return (
    <div className="relative overflow-x-auto">
      <table className="w-full whitespace-nowrap text-xs">
        <thead className="text-left text-zinc-500">
          <tr>
            <th className="py-1 pr-3 font-medium">Nº</th>
            <th className="py-1 pr-3 font-medium">Vencimento</th>
            <th className="py-1 pr-3 text-right font-medium">Amortização</th>
            <th className="py-1 pr-3 text-right font-medium">Juros</th>
            <th className="py-1 pr-3 text-right font-medium">Correção</th>
            <th className="py-1 pr-3 text-right font-medium">Seguros/taxas</th>
            <th className="py-1 pr-3 text-right font-medium">Prestação</th>
            <th className="py-1 pr-3 text-right font-medium">Saldo</th>
            <th className="py-1 font-medium">Situação</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-100">
          {rows.map((r, i) => (
            <tr key={`${r.kind}-${r.number ?? ""}-${r.due_date}-${i}`} className={r.kind === "extra" ? "bg-emerald-50/60" : ""}>
              <td className="py-1 pr-3">{r.kind === "extra" ? "Extra" : r.kind === "grace" ? "Carência" : r.number}</td>
              <td className="py-1 pr-3">{date(r.due_date)}</td>
              <td className="py-1 pr-3 text-right">{formatBRL(r.amortization)}</td>
              <td className="py-1 pr-3 text-right">{r.kind === "extra" ? "—" : formatBRL(r.interest)}</td>
              <td className="py-1 pr-3 text-right">{r.kind === "extra" ? "—" : formatBRL(r.correction)}</td>
              <td className="py-1 pr-3 text-right">{r.kind === "extra" ? "—" : formatBRL(r.fees)}</td>
              <td className="py-1 pr-3 text-right font-medium">{formatBRL(r.paid_amount ?? r.total)}</td>
              <td className="py-1 pr-3 text-right">{r.balance_after ? formatBRL(r.balance_after) : "—"}</td>
              <td className="py-1 text-zinc-500">
                {r.status === "paid" ? (r.paid_on ? `✓ pago ${date(r.paid_on)}` : "✓ pago") : r.status === "estimated" ? "estimado" : "previsto"}
                {r.removable && onRemove && (
                  <button type="button" onClick={() => onRemove(r)} className="ml-2 text-red-600 hover:underline">
                    remover
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ExtraCard({ f }: { f: Detail }) {
  const [amount, setAmount] = useState("");
  const [mode, setMode] = useState<ExtraMode>("term");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const simulate = useSimulateExtra();
  const add = useAddExtra();
  const value = parseAmount(amount);
  const result = simulate.data;

  async function run() {
    setError(null);
    setSaved(false);
    if (!value || value <= 0) return setError("Informe o valor da amortização.");
    try {
      await simulate.mutateAsync({ id: f.id, amount: value.toFixed(2), mode });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível simular.");
    }
  }

  async function register() {
    if (!value) return;
    try {
      await add.mutateAsync({ id: f.id, date: todayISO(), amount: value.toFixed(2), mode });
      setSaved(true);
      simulate.reset();
      setAmount("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível registrar.");
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">E se eu amortizar?</h2>
      <p className="mt-0.5 text-sm text-zinc-500">Compare quanto você economiza pagando uma parte do saldo agora.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
        <Field
          id="extra-amount"
          label="Valor (R$)"
          inputMode="decimal"
          placeholder="0,00"
          value={amount}
          onChange={(e) => {
            setAmount(e.target.value);
            simulate.reset();
          }}
          onBlur={() => {
            const v = parseAmount(amount);
            if (v !== null) setAmount(formatAmountInput(v));
          }}
        />
        <div className="sm:w-72">
          <Segmented
            label="Tipo de amortização"
            value={mode}
            onChange={(m) => {
              setMode(m);
              simulate.reset();
            }}
            options={[
              { value: "term", label: "Reduzir prazo" },
              { value: "payment", label: "Reduzir parcela" },
            ]}
          />
        </div>
      </div>
      {error && (
        <div className="mt-3">
          <Alert>{error}</Alert>
        </div>
      )}
      {saved && <p className="mt-3 text-sm text-emerald-700">✓ Amortização registrada. A projeção já foi recalculada.</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        <SecondaryButton type="button" onClick={run} disabled={simulate.isPending}>
          {simulate.isPending ? "Calculando…" : "Simular"}
        </SecondaryButton>
      </div>
      {result && (
        <div className="mt-3 rounded-xl bg-zinc-50 p-3.5 text-sm">
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Kpi label="Economia total" value={formatBRL(result.total_saved)} hint={`juros: ${formatBRL(result.interest_saved)}`} />
            {mode === "term" ? (
              <Kpi label="Prazo" value={`${result.months_saved} meses a menos`} hint={`quita em ${monthYear(result.new_end)}`} />
            ) : (
              <Kpi
                label="Nova prestação"
                value={result.new_payment ? formatBRL(result.new_payment) : "—"}
                hint={result.base_payment ? `antes ${formatBRL(result.base_payment)}` : undefined}
              />
            )}
            <Kpi label="Sem amortizar, quita em" value={monthYear(result.base_end)} />
            <Kpi label="Retorno sobre o valor" value={formatPercent(Number(result.total_saved) / Number(result.amount))} hint="economia ÷ valor amortizado" />
          </dl>
          <p className="mt-3 text-xs text-zinc-500">
            Estimativa com a TR e os seguros atuais. Confirme o valor exato com o banco antes de pagar.
          </p>
          <Button type="button" className="mt-3" onClick={register} loading={add.isPending}>
            Já paguei — registrar esta amortização
          </Button>
        </div>
      )}
    </Card>
  );
}

function SettingsCard({ f, onDeleted }: { f: Detail; onDeleted: () => void }) {
  const update = useUpdateFinancing();
  const remove = useDeleteFinancing();
  const [index, setIndex] = useState(Number(f.index_monthly_pct).toFixed(4).replace(".", ","));
  const [fees, setFees] = useState(formatAmountInput(Number(f.monthly_fees)));
  const [name, setName] = useState(f.name);
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setError(null);
    const i = Number(index.replace(",", "."));
    if (!Number.isFinite(i)) return setError("Índice inválido.");
    try {
      await update.mutateAsync({
        id: f.id,
        patch: { name: name.trim() || f.name, index_monthly_pct: i.toFixed(4), monthly_fees: (parseAmount(fees) ?? 0).toFixed(2) },
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Premissas da projeção</h2>
      <p className="mt-0.5 text-sm text-zinc-500">
        {f.system === "sac" ? "SAC" : "Tabela Price"} · {Number(f.annual_rate).toFixed(2).replace(".", ",")}% a.a.
        {f.index_name ? ` + ${f.index_name}` : ""} · {f.term_months} meses
        {f.cet_pct ? ` · CET ${Number(f.cet_pct).toFixed(2).replace(".", ",")}%` : ""}
      </p>
      {error && (
        <div className="mt-3">
          <Alert>{error}</Alert>
        </div>
      )}
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <Field id="fs-name" label="Nome" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
        <Field id="fs-index" label={`${f.index_name ?? "Correção"} (% ao mês)`} inputMode="decimal" value={index} onChange={(e) => setIndex(e.target.value)} />
        <Field id="fs-fees" label="Seguros e taxas por mês (R$)" inputMode="decimal" value={fees} onChange={(e) => setFees(e.target.value)} />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <SecondaryButton type="button" onClick={save} disabled={update.isPending}>
          {update.isPending ? "Salvando…" : "Salvar premissas"}
        </SecondaryButton>
        <button
          type="button"
          onClick={async () => {
            if (!confirm) return setConfirm(true);
            await remove.mutateAsync(f.id);
            onDeleted();
          }}
          className={`rounded-xl px-3 py-2 text-sm font-medium ${confirm ? "bg-red-600 text-white" : "text-red-600 hover:bg-red-50"}`}
        >
          {confirm ? "Confirmar exclusão" : "Excluir financiamento"}
        </button>
      </div>
    </Card>
  );
}

export function FinancingDetailView({ id, onBack, onImport }: { id: string; onBack: () => void; onImport: () => void }) {
  const financing = useFinancing(id);
  const removeEntry = useDeleteFinancingEntry();
  const [showAll, setShowAll] = useState(false);
  const f = financing.data;

  if (financing.isError) return <Alert>{financing.error.message}</Alert>;
  if (!f) return <p className="py-10 text-center text-sm text-zinc-500">Carregando…</p>;

  const upcoming = showAll ? f.projection : f.projection.slice(0, 12);
  const amortized = Number(f.amortized_pct);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button type="button" onClick={onBack} className="text-sm font-medium text-brand-600">
          ‹ Financiamentos
        </button>
        {f.source === "import" && (
          <SecondaryButton type="button" onClick={onImport}>
            Importar extrato mais recente
          </SecondaryButton>
        )}
      </div>

      <Card>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-lg font-semibold">{f.name}</h2>
          <p className="text-sm text-zinc-500">{f.lender ?? ""}</p>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
          <Kpi
            label="Saldo devedor"
            value={formatBRL(f.current_balance)}
            hint={f.balance_estimated ? (f.last_statement_date ? `estimado desde o extrato de ${date(f.last_statement_date)}` : "estimado pelo contrato") : "conforme o extrato"}
          />
          <Kpi label="Próxima prestação" value={f.next_payment ? formatBRL(f.next_payment) : "—"} hint={f.next_due ? `vence ${date(f.next_due)}` : undefined} />
          <Kpi label="Parcelas" value={`${f.paid_installments} pagas`} hint={`faltam ${f.remaining_installments}`} />
          <Kpi label="Quitação prevista" value={monthYear(f.end_date)} />
          <Kpi label="Valor financiado" value={formatBRL(f.principal)} />
          <Kpi label="Já pago" value={formatBRL(f.paid_so_far)} hint="prestações + amortizações" />
          <Kpi label="Juros e correção a pagar" value={formatBRL(f.interest_remaining)} hint="estimativa até o fim" />
          <Kpi label="Total a pagar" value={formatBRL(f.total_remaining)} hint="todas as prestações restantes" />
        </div>
        <div className="mt-4">
          <div className="flex justify-between text-xs text-zinc-500">
            <span>Amortizado</span>
            <span>{formatPercent(amortized, 1)} do valor financiado</span>
          </div>
          <div className="mt-1 h-2 rounded-full bg-zinc-100" role="progressbar" aria-valuenow={Math.round(amortized * 100)} aria-valuemin={0} aria-valuemax={100} aria-label="Parte já amortizada">
            <div className="h-full rounded-full bg-[var(--chart-series-1)]" style={{ width: `${Math.max(amortized * 100, 1)}%` }} />
          </div>
        </div>
        <div className="mt-5">
          <BalanceChart principal={f.principal} history={f.history} projection={f.projection} />
        </div>
      </Card>

      <ExtraCard f={f} />

      <Card>
        <h2 className="text-base font-semibold">Próximas prestações</h2>
        <p className="mt-0.5 text-xs text-zinc-500">
          Projeção com {f.index_name ?? "correção"} de {Number(f.index_monthly_pct).toFixed(4).replace(".", ",")}% ao mês e seguros/taxas de{" "}
          {formatBRL(f.monthly_fees)}. O banco recalcula todo mês, então os valores mudam um pouco.
        </p>
        <div className="mt-3">
          <ScheduleTable rows={upcoming} onRemove={(r) => r.entry_id && removeEntry.mutate({ id: f.id, entryId: r.entry_id })} />
        </div>
        {f.projection.length > 12 && (
          <button type="button" onClick={() => setShowAll(!showAll)} className="mt-3 text-sm font-medium text-brand-600">
            {showAll ? "Mostrar só as próximas 12" : `Ver todas as ${f.projection.length}`}
          </button>
        )}
      </Card>

      {f.history.length > 0 && (
        <Card>
          <h2 className="text-base font-semibold">Histórico</h2>
          <div className="mt-3">
            <ScheduleTable rows={[...f.history].reverse()} onRemove={(r) => r.entry_id && removeEntry.mutate({ id: f.id, entryId: r.entry_id })} />
          </div>
        </Card>
      )}

      <SettingsCard key={f.id + f.index_monthly_pct + f.monthly_fees} f={f} onDeleted={onBack} />
    </div>
  );
}
