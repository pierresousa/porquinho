"use client";

import { useState } from "react";

import { BalanceChart } from "@/components/financing/balance-chart";
import { Alert, Button, Card, Field, SecondaryButton, Segmented } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { formatAmountInput, formatBRL, formatPercent, parseAmount, todayISO } from "@/lib/format";
import {
  useAddExtra,
  useDeleteFinancing,
  useDeleteFinancingEntry,
  useFgtsAction,
  useFgtsHolders,
  useFinancing,
  useSimulateExtra,
  useUpdateFinancing,
} from "@/lib/queries";
import type { ExtraMode, FgtsHolder, FinancingDetail as Detail, PayoffResult, ScheduleRow } from "@/lib/types";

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

function PaidCard({ f }: { f: Detail }) {
  const down = Number(f.down_payment ?? 0);
  const installments = Number(f.paid_installments_total);
  const extras = Number(f.paid_extras_total);
  const total = down + Number(f.paid_so_far);
  const principal = Number(f.paid_principal);
  const charges = Number(f.paid_charges);
  // Do que as prestações abateram de verdade: amortizado total − amortizações extras.
  const fromInstallments = Math.max(0, principal - extras);
  const own = down + principal;
  const ownPct = total > 0 ? own / total : 0;
  const instPct = installments > 0 ? fromInstallments / installments : 0;

  return (
    <Card>
      <h2 className="text-base font-semibold">O que você já pagou</h2>
      <p className="mt-0.5 text-sm text-zinc-500">Tudo o que saiu do bolso até hoje, e quanto disso abateu a dívida.</p>
      <div className="mt-4 grid gap-6 md:grid-cols-2">
        <dl className="space-y-3 text-sm">
          <div className="flex items-baseline justify-between gap-3">
            <dt className="text-zinc-600">
              Entrada
              {!f.down_payment && <span className="block text-xs text-zinc-400">informe nas premissas</span>}
            </dt>
            <dd className="tabular-nums">{formatBRL(down)}</dd>
          </div>
          <div>
            <div className="flex items-baseline justify-between gap-3">
              <dt className="text-zinc-600">
                Prestações ({f.paid_installments})
                <span className="block text-xs text-zinc-400">
                  {f.paid_confirmed ? `${f.paid_confirmed} conferidas no extrato` : "estimadas pelo contrato"}
                </span>
              </dt>
              <dd className="tabular-nums">{formatBRL(installments)}</dd>
            </div>
            <div className="mt-1.5 flex h-1.5 overflow-hidden rounded-full bg-zinc-100" aria-hidden="true">
              <div className="h-full bg-[var(--chart-series-1)]" style={{ width: `${instPct * 100}%` }} />
              <div className="h-full bg-rose-300" style={{ width: `${(1 - instPct) * 100}%` }} />
            </div>
            <p className="mt-1 text-xs text-zinc-600">
              abateu do saldo <strong className="tabular-nums">{formatBRL(fromInstallments)}</strong> ({formatPercent(instPct, 1)})
              {" · "}juros, correção e seguros <strong className="tabular-nums">{formatBRL(Math.max(0, installments - fromInstallments))}</strong>
            </p>
          </div>
          <div className="flex items-baseline justify-between gap-3">
            <dt className="text-zinc-600">
              Amortizações extras
              <span className="block text-xs text-zinc-400">100% abate o saldo</span>
            </dt>
            <dd className="tabular-nums">{formatBRL(extras)}</dd>
          </div>
          <div className="flex items-baseline justify-between gap-3 border-t border-zinc-200 pt-2 font-semibold">
            <dt>Total pago</dt>
            <dd className="tabular-nums">{formatBRL(total)}</dd>
          </div>
        </dl>
        <div>
          <div className="flex h-3 overflow-hidden rounded-full bg-zinc-100" aria-hidden="true">
            <div className="h-full bg-[var(--chart-series-1)]" style={{ width: `${ownPct * 100}%` }} />
            <div className="h-full bg-rose-300" style={{ width: `${(1 - ownPct) * 100}%` }} />
          </div>
          <dl className="mt-3 space-y-2 text-sm">
            <div className="flex items-baseline justify-between gap-3">
              <dt className="flex items-center gap-2 font-medium text-zinc-800">
                <span className="h-2.5 w-2.5 rounded-sm bg-[var(--chart-series-1)]" aria-hidden="true" />
                Virou patrimônio
              </dt>
              <dd className="font-semibold tabular-nums">{formatBRL(own)}</dd>
            </div>
            <div className="space-y-1 pl-[1.125rem] text-xs text-zinc-600">
              <div className="flex justify-between gap-3"><span>entrada</span><span className="tabular-nums">{formatBRL(down)}</span></div>
              <div className="flex justify-between gap-3"><span>amortizações extras</span><span className="tabular-nums">{formatBRL(Math.min(extras, principal))}</span></div>
              <div className="flex justify-between gap-3">
                <span>amortização das prestações</span>
                <span className="font-semibold tabular-nums text-zinc-800">{formatBRL(fromInstallments)}</span>
              </div>
            </div>
            <div className="flex items-baseline justify-between gap-3 pt-1">
              <dt className="flex items-center gap-2 font-medium text-zinc-800">
                <span className="h-2.5 w-2.5 rounded-sm bg-rose-300" aria-hidden="true" />
                Juros, correção e seguros
              </dt>
              <dd className="font-semibold tabular-nums">{formatBRL(charges)}</dd>
            </div>
          </dl>
          <p className="mt-3 text-xs text-zinc-500">
            {formatPercent(ownPct)} do que você pagou já é seu, mas só {formatPercent(instPct, 1)} das prestações abateu
            a dívida até agora: no começo, quase toda a prestação é juros. Amortizado = valor financiado − saldo devedor
            de hoje{f.index_name ? ` (a correção pela ${f.index_name} aumenta o saldo e entra como custo)` : ""}.
          </p>
        </div>
      </div>
    </Card>
  );
}

function PayoffCard({ f }: { f: Detail }) {
  const fgts = useFgtsHolders();
  const [extra, setExtra] = useState("");
  const [selic, setSelic] = useState("");
  const [ir, setIr] = useState("15");
  const [useFgts, setUseFgts] = useState(true);
  const [result, setResult] = useState<PayoffResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const hasFgts = (fgts.data ?? []).length > 0;

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const s = Number(selic.replace(",", "."));
      setResult(await api<PayoffResult>(`/financings/${f.id}/payoff`, {
        method: "POST",
        json: {
          extra: (parseAmount(extra) ?? 0).toFixed(2),
          selic: selic && Number.isFinite(s) && s > 0 ? s.toFixed(2) : null,
          ir_pct: (Number(ir.replace(",", ".")) || 0).toFixed(1),
          use_fgts: useFgts,
        },
      }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível simular.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Quitar mais cedo</h2>
      <p className="mt-0.5 text-sm text-zinc-500">
        Compara, com o mesmo dinheiro saindo do bolso: amortizar todo mês, juntar na Selic e quitar de uma vez, usar o
        FGTS a cada 2 anos e as combinações com o FGTS.
      </p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <Field id="po-extra" label="Quanto a mais por mês (R$)" inputMode="decimal" placeholder="0,00" value={extra}
          onChange={(e) => setExtra(e.target.value)} />
        <Field id="po-selic" label="Selic (% a.a.)" inputMode="decimal" placeholder="atual do Banco Central" value={selic}
          onChange={(e) => setSelic(e.target.value)} />
        <Field id="po-ir" label="IR sobre o rendimento (%)" inputMode="decimal" value={ir} hint="15% para mais de 2 anos."
          onChange={(e) => setIr(e.target.value)} />
      </div>
      <label className="mt-3 flex items-center gap-2 text-sm text-zinc-700">
        <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={useFgts} disabled={!hasFgts}
          onChange={(e) => setUseFgts(e.target.checked)} />
        Incluir o FGTS {hasFgts ? "" : "(cadastre quem é CLT abaixo)"}
      </label>
      <Button className="mt-3" loading={busy} onClick={run}>Comparar</Button>
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}

      {result && (
        <div className="mt-4 space-y-3">
          <p className="rounded-xl bg-zinc-50 p-3 text-sm text-zinc-700">
            {result.verdict}{" "}
            <span className="text-xs text-zinc-500">
              Selic {Number(result.selic).toFixed(2).replace(".", ",")}% a.a.
              {result.selic_source === "bcb" ? " (Banco Central)" : result.selic_source === "fallback" ? " (estimada; Banco Central fora do ar)" : ""}.
            </span>
          </p>
          <div className="relative overflow-x-auto">
            <table className="w-full min-w-[560px] text-sm">
              <thead className="text-left text-xs text-zinc-500">
                <tr>
                  <th className="py-2 pr-3 font-medium">Estratégia</th>
                  <th className="py-2 pr-3 text-right font-medium">Quita em</th>
                  <th className="py-2 pr-3 text-right font-medium">Juros e encargos</th>
                  <th className="py-2 pr-3 text-right font-medium">Rendimento</th>
                  <th className="py-2 text-right font-medium">Economia</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 align-top">
                {result.scenarios.map((s) => (
                  <tr key={s.key} className={s.best ? "bg-emerald-50/70" : ""}>
                    <td className="py-2.5 pr-3">
                      <span className="font-medium">{s.title}</span>
                      {s.best && <span className="ml-2 rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-800">melhor</span>}
                      <span className="block text-xs text-zinc-500">{s.note}</span>
                    </td>
                    <td className="py-2.5 pr-3 text-right">
                      {monthYear(s.end)}
                      {s.months_saved > 0 && <span className="block text-xs text-emerald-700">{s.months_saved} meses antes</span>}
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{formatBRL(s.charges)}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{Number(s.earnings) ? formatBRL(s.earnings) : "—"}</td>
                    <td className="py-2.5 text-right font-semibold tabular-nums">{Number(s.saved) > 0 ? formatBRL(s.saved) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-zinc-500">
            Economia = juros e encargos a menos que &ldquo;Como está&rdquo;, somando o que o dinheiro guardado rendeu. FGTS
            rende cerca de 3% a.a. e recebe 8% do salário bruto (13 salários + 1/3 de férias por ano). Simulação: o banco
            pode ter regras próprias para usar o FGTS.
          </p>
        </div>
      )}
      <FgtsHolders />
    </Card>
  );
}

function FgtsHolders() {
  const fgts = useFgtsHolders();
  const save = useFgtsAction((body: { id?: string; data: object }) =>
    body.id
      ? api<FgtsHolder[]>(`/fgts/${body.id}`, { method: "PUT", json: body.data })
      : api<FgtsHolder[]>("/fgts", { method: "POST", json: body.data }),
  );
  const remove = useFgtsAction((id: string) => api<void>(`/fgts/${id}`, { method: "DELETE" }));
  // null = formulário fechado; "new" = adicionando; id = editando essa pessoa.
  const [editing, setEditing] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [gross, setGross] = useState("");
  const [balance, setBalance] = useState("");
  const [error, setError] = useState<string | null>(null);
  const current = (fgts.data ?? []).find((h) => h.id === editing);

  function open(h?: FgtsHolder) {
    setError(null);
    setEditing(h ? h.id : "new");
    setName(h?.name ?? "");
    setGross(h ? formatAmountInput(Number(h.gross_salary)) : "");
    setBalance(h ? formatAmountInput(Number(h.balance)) : "");
  }

  function close() {
    setEditing(null);
    setError(null);
  }

  const form = (
    <form
      className="mt-2 grid gap-2 sm:grid-cols-4 sm:items-end"
      onSubmit={async (e) => {
        e.preventDefault();
        setError(null);
        const g = parseAmount(gross);
        if (!name.trim() || !g) return setError("Informe o nome e o salário bruto.");
        const b = parseAmount(balance) ?? 0;
        // A data do saldo só muda quando o saldo muda (é a partir dela que os depósitos são somados).
        const sameBalance = current && Number(current.balance) === b;
        try {
          await save.mutateAsync({
            id: current?.id,
            data: {
              name: name.trim(), gross_salary: g.toFixed(2), balance: b.toFixed(2),
              balance_date: sameBalance ? current.balance_date : todayISO(),
            },
          });
          close();
        } catch (err) {
          setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
        }
      }}
    >
      <Field id="fg-name" label="Nome" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
      <Field id="fg-gross" label="Salário bruto (R$)" inputMode="decimal" value={gross} onChange={(e) => setGross(e.target.value)} />
      <Field id="fg-balance" label="Saldo do FGTS hoje (R$)" inputMode="decimal" value={balance} onChange={(e) => setBalance(e.target.value)} />
      <div className="flex gap-2">
        <Button type="submit" loading={save.isPending}>Salvar</Button>
        <SecondaryButton type="button" onClick={close}>Cancelar</SecondaryButton>
      </div>
    </form>
  );

  return (
    <div className="mt-5 border-t border-zinc-100 pt-4">
      <h3 className="text-sm font-semibold">FGTS de quem é CLT</h3>
      <ul className="mt-2 space-y-1.5 text-sm">
        {(fgts.data ?? []).map((h) =>
          editing === h.id ? (
            <li key={h.id}>{form}</li>
          ) : (
            <li key={h.id} className="flex flex-wrap items-baseline justify-between gap-2">
              <span>
                <span className="font-medium">{h.name}</span>{" "}
                <span className="text-xs text-zinc-500">
                  salário bruto {formatBRL(h.gross_salary)} · saldo {formatBRL(h.balance)}
                  {h.balance_date ? ` em ${h.balance_date.split("-").reverse().join("/")}` : ""} · deposita ~
                  {formatBRL(h.monthly_deposit)}/mês
                </span>
              </span>
              <span className="flex gap-3">
                <button type="button" className="text-xs font-medium text-brand-600" onClick={() => open(h)}>Editar</button>
                <button type="button" className="text-xs text-zinc-400 hover:text-red-600" onClick={() => remove.mutate(h.id)}>Remover</button>
              </span>
            </li>
          ),
        )}
      </ul>
      {editing === "new" ? (
        form
      ) : (
        <button type="button" className="mt-2 text-sm font-medium text-brand-600" onClick={() => open()}>
          Adicionar pessoa
        </button>
      )}
      {error && <div className="mt-2"><Alert>{error}</Alert></div>}
      <p className="mt-2 text-xs text-zinc-500">
        O saldo aparece no app do FGTS. Ele não é lido automaticamente: atualize aqui de vez em quando.
      </p>
    </div>
  );
}

function SettingsCard({ f, onDeleted }: { f: Detail; onDeleted: () => void }) {
  const update = useUpdateFinancing();
  const remove = useDeleteFinancing();
  const [index, setIndex] = useState(Number(f.index_monthly_pct).toFixed(4).replace(".", ","));
  const [fees, setFees] = useState(formatAmountInput(Number(f.monthly_fees)));
  const [name, setName] = useState(f.name);
  const [down, setDown] = useState(f.down_payment ? formatAmountInput(Number(f.down_payment)) : "");
  const [assetValue, setAssetValue] = useState(f.property_value ? formatAmountInput(Number(f.property_value)) : "");
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setError(null);
    const i = Number(index.replace(",", "."));
    if (!Number.isFinite(i)) return setError("Índice inválido.");
    try {
      await update.mutateAsync({
        id: f.id,
        patch: {
          name: name.trim() || f.name, index_monthly_pct: i.toFixed(4), monthly_fees: (parseAmount(fees) ?? 0).toFixed(2),
          down_payment: parseAmount(down) ? parseAmount(down)!.toFixed(2) : null,
          property_value: parseAmount(assetValue) ? parseAmount(assetValue)!.toFixed(2) : null,
        },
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
        <Field id="fs-down" label="Entrada (R$)" inputMode="decimal" placeholder="0,00" hint="Inclua o FGTS usado na compra."
          value={down} onChange={(e) => setDown(e.target.value)} />
        <Field id="fs-asset" label="Valor do bem (R$, opcional)" inputMode="decimal"
          placeholder={f.down_payment ? formatAmountInput(Number(f.down_payment) + Number(f.principal)) : "entrada + financiado"}
          value={assetValue} onChange={(e) => setAssetValue(e.target.value)} />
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
          <Kpi label="Valor do bem" value={f.asset_value ? formatBRL(f.asset_value) : "—"}
            hint={f.down_payment ? `entrada de ${formatBRL(f.down_payment)}` : "informe a entrada nas premissas"} />
          <Kpi label="Valor financiado" value={formatBRL(f.principal)} />
          <Kpi label="Já pago" value={formatBRL(f.paid_so_far)} hint="prestações + amortizações" />
          <Kpi label="Juros e correção a pagar" value={formatBRL(f.interest_remaining)} hint="estimativa até o fim" />
          <Kpi label="Total a pagar" value={formatBRL(f.total_remaining)} hint="todas as prestações restantes" />
          {f.total_cost && (
            <Kpi label="Custo total do bem" value={formatBRL(f.total_cost)} hint="entrada + tudo pago + tudo que falta" />
          )}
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

      <PaidCard f={f} />
      <PayoffCard f={f} />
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
