"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { InvestmentFlowsCard } from "@/components/investments/flows-card";
import { Alert, Button, Card, Field, SecondaryButton, SelectField } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { formatAmountInput, formatBRL, formatCompactBRL, formatMonthShort, formatShortDate, parseAmount } from "@/lib/format";
import { useFinancings, useGoodsAction, useWealth } from "@/lib/queries";
import type { WealthGood } from "@/lib/types";

const ENVELOPES_KEY = "porquinho:wealth:envelopes";
const DEBTS_KEY = "porquinho:wealth-debts";
const KINDS: { value: WealthGood["kind"]; label: string; icon: string }[] = [
  { value: "apartamento", label: "Apartamento", icon: "🏢" },
  { value: "casa", label: "Casa", icon: "🏠" },
  { value: "terreno", label: "Terreno", icon: "🌳" },
  { value: "carro", label: "Carro", icon: "🚗" },
  { value: "moto", label: "Moto", icon: "🏍️" },
  { value: "outro", label: "Outro", icon: "📦" },
];

const TONE: Record<string, string> = {
  goods: "bg-violet-500",
  paid: "bg-indigo-400",
  cash: "bg-teal-500",
  reserve: "bg-emerald-500",
  stocks: "bg-sky-500",
  crypto: "bg-amber-500",
  debts: "bg-rose-500",
};

function GoodForm({ good, onDone }: { good?: WealthGood; onDone: () => void }) {
  const financings = useFinancings();
  const save = useGoodsAction((body: object) =>
    good ? api(`/wealth/assets/${good.id}`, { method: "PUT", json: body }) : api("/wealth/assets", { method: "POST", json: body }),
  );
  const [kind, setKind] = useState<WealthGood["kind"]>(good?.kind ?? "apartamento");
  const [name, setName] = useState(good?.name ?? "");
  const [value, setValue] = useState(good ? formatAmountInput(Number(good.value)) : "");
  const [cost, setCost] = useState(good?.purchase_value ? formatAmountInput(Number(good.purchase_value)) : "");
  const [date, setDate] = useState(good?.purchase_date ?? "");
  const [financingId, setFinancingId] = useState(good?.financing_id ?? "");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const v = parseAmount(value);
    if (!name.trim()) return setError("Dê um nome (ex.: Apartamento Centro, Onix 2022).");
    if (v === null || v < 0) return setError("Quanto o bem vale hoje?");
    try {
      await save.mutateAsync({
        kind, name: name.trim(), value: v.toFixed(2),
        purchase_value: parseAmount(cost) ? parseAmount(cost)!.toFixed(2) : null,
        purchase_date: date || null, financing_id: financingId || null,
      });
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-3 space-y-3 rounded-xl bg-zinc-50 p-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <SelectField id={`g-kind-${good?.id ?? "new"}`} label="Tipo" value={kind} onChange={(e) => setKind(e.target.value as WealthGood["kind"])}>
          {KINDS.map((k) => <option key={k.value} value={k.value}>{k.icon} {k.label}</option>)}
        </SelectField>
        <Field id={`g-name-${good?.id ?? "new"}`} label="Nome" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
        <Field id={`g-value-${good?.id ?? "new"}`} label="Quanto vale hoje (R$)" inputMode="decimal" value={value}
          hint="Tabela FIPE para veículos; avaliação ou anúncios parecidos para imóveis." onChange={(e) => setValue(e.target.value)} />
        <Field id={`g-cost-${good?.id ?? "new"}`} label="Quanto pagou (R$, para o IR)" inputMode="decimal" value={cost}
          onChange={(e) => setCost(e.target.value)} />
        <Field id={`g-date-${good?.id ?? "new"}`} label="Data da compra" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        <SelectField id={`g-fin-${good?.id ?? "new"}`} label="Financiamento (opcional)" value={financingId}
          onChange={(e) => setFinancingId(e.target.value)}>
          <option value="">Nenhum</option>
          {(financings.data ?? []).map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
        </SelectField>
      </div>
      {error && <Alert>{error}</Alert>}
      <div className="flex gap-2">
        <Button type="submit" loading={save.isPending}>Salvar</Button>
        <SecondaryButton type="button" onClick={onDone}>Cancelar</SecondaryButton>
      </div>
    </form>
  );
}

function GoodsCard({ goods }: { goods: WealthGood[] }) {
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const remove = useGoodsAction((id: string) => api<void>(`/wealth/assets/${id}`, { method: "DELETE" }));
  return (
    <Card className="lg:col-span-2">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold">Bens</h2>
          <p className="mt-0.5 text-sm text-zinc-500">Imóveis, veículos e outros bens que fazem parte do patrimônio.</p>
        </div>
        {!adding && <SecondaryButton onClick={() => setAdding(true)}>Adicionar bem</SecondaryButton>}
      </div>
      {adding && <GoodForm onDone={() => setAdding(false)} />}
      {goods.length === 0 && !adding ? (
        <p className="mt-3 text-sm text-zinc-500">Nenhum bem cadastrado.</p>
      ) : (
        <ul className="mt-3 divide-y divide-zinc-100">
          {goods.map((g) => (
            <li key={g.id} className="py-3">
              {editing === g.id ? (
                <GoodForm good={g} onDone={() => setEditing(null)} />
              ) : (
                <div className="flex flex-wrap items-start gap-3">
                  <span className="text-2xl" aria-hidden="true">{KINDS.find((k) => k.value === g.kind)?.icon}</span>
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-zinc-900">{g.name}</p>
                    <p className="text-xs text-zinc-500">
                      {g.purchase_value
                        ? `pago ${formatBRL(g.purchase_value)}${g.purchase_date ? ` em ${formatShortDate(g.purchase_date)}` : ""}`
                        : g.purchase_date
                          ? `comprado em ${formatShortDate(g.purchase_date)} (informe quanto pagou para o IR)`
                          : "sem valor de compra"}
                      {g.financing_name
                        ? ` · financiado (${g.financing_name}): já pago ${formatBRL(g.financing_paid ?? 0)}, falta ${formatBRL(g.financing_balance ?? 0)}`
                        : ""}
                    </p>
                    <div className="mt-1 flex gap-3 text-xs">
                      <button type="button" className="text-brand-600" onClick={() => setEditing(g.id)}>Editar</button>
                      <button type="button" className="text-zinc-400 hover:text-red-600" onClick={() => remove.mutate(g.id)}>Remover</button>
                    </div>
                  </div>
                  <span className="shrink-0 font-semibold tabular-nums">{formatBRL(g.value)}</span>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export function WealthPanel() {
  const { data, isLoading } = useWealth();
  const [withDebts, setWithDebts] = useState(true);
  const [withEnvelopes, setWithEnvelopes] = useState(true);
  useEffect(() => {
    try {
      if (localStorage.getItem(ENVELOPES_KEY) === "no") setWithEnvelopes(false);
    } catch {
      /* armazenamento indisponível: fica o padrão */
    }
  }, []);
  function toggleEnvelopes(next: boolean) {
    setWithEnvelopes(next);
    try {
      localStorage.setItem(ENVELOPES_KEY, next ? "yes" : "no");
    } catch {
      /* ignora */
    }
  }
  useEffect(() => {
    try {
      if (localStorage.getItem(DEBTS_KEY) === "no") setWithDebts(false);
    } catch {
      /* armazenamento indisponível: fica o padrão */
    }
  }, []);
  function toggleDebts(next: boolean) {
    setWithDebts(next);
    try {
      localStorage.setItem(DEBTS_KEY, next ? "yes" : "no");
    } catch {
      /* ignora */
    }
  }
  if (isLoading || !data) return <div className="h-48 animate-pulse rounded-2xl bg-zinc-100" />;
  const assets = Number(data.assets) || 1;
  const change = data.change !== null ? Number(data.change) : null;
  const points = data.history.map((h) => ({
    label: formatMonthShort(h.month),
    total: withDebts ? Number(h.total) : Number(h.assets),
  }));
  const hasLinked = data.goods.some((g) => g.financing_id);
  const envelopes = Number(data.envelopes ?? 0);
  // O dinheiro das caixinhas já está nas contas; tirar do total mostra só o que está livre.
  const envelopesOut = !withEnvelopes && envelopes > 0 ? envelopes : 0;
  const parts = data.parts.filter((p) => (p.key !== "debts" || (withDebts && hasLinked)) && ((p.key !== "paid" && p.key !== "cash") || Number(p.value) > 0));

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card className="lg:col-span-2">
        <p className="flex flex-wrap items-baseline justify-between gap-2 text-sm text-zinc-500">
          Patrimônio total
          {data.cached_at && (
            <span className="text-xs text-zinc-400">
              cotações de {new Date(data.cached_at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}
            </span>
          )}
        </p>
        <p className="mt-1 text-4xl font-semibold tracking-tight tabular-nums text-zinc-900">
          {formatBRL((withDebts && hasLinked ? Number(data.total) : Number(data.total_without_debts)) - envelopesOut)}
        </p>
        <p className="mt-1 text-sm text-zinc-600">
          {withDebts && hasLinked
            ? `${formatBRL(data.assets)} em bens e investimentos − ${formatBRL(data.debts)} ainda devidos dos bens financiados`
            : `${formatBRL(data.assets)} em bens, investimentos e no que já foi pago de financiamentos`}
          {withDebts && change !== null && (
            <span className={change >= 0 ? "text-emerald-700" : "text-rose-700"}>
              {" "}· {change >= 0 ? "+" : "−"}{formatBRL(Math.abs(change))} desde o mês passado
            </span>
          )}
        </p>
        {hasLinked && (
          <label className="mt-3 flex w-fit items-center gap-2 text-sm text-zinc-700">
            <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={withDebts}
              onChange={(e) => toggleDebts(e.target.checked)} />
            Descontar o saldo devedor dos bens financiados
          </label>
        )}
        {envelopes !== 0 && (
          <div className="mt-3 text-sm text-zinc-700">
            <p>
              Caixinhas: <strong className="tabular-nums">{formatBRL(envelopes)}</strong>{" "}
              <span className="text-zinc-500">(já dentro do dinheiro das contas, com destino certo)</span>
            </p>
            <label className="mt-1 flex w-fit items-center gap-2">
              <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={withEnvelopes}
                onChange={(e) => toggleEnvelopes(e.target.checked)} />
              Incluir as caixinhas no total
            </label>
          </div>
        )}
      </Card>

      <Card>
        <h2 className="text-base font-semibold">Do que é feito</h2>
        <ul className="mt-4 space-y-4">
          {data.goods.map((g) => {
            const owed = withDebts && g.financing_id ? Number(g.financing_balance ?? 0) : 0;
            const net = Number(g.value) - owed;
            const icon = KINDS.find((k) => k.value === g.kind)?.icon;
            return (
              <li key={g.id}>
                <div className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="min-w-0">
                    <span className="font-medium text-zinc-800">
                      {icon} {g.name}
                    </span>
                    {g.financing_id && (
                      <span className="ml-2 rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700">
                        financiado
                      </span>
                    )}
                    {owed > 0 && (
                      <span className="block text-xs text-zinc-500">
                        vale {formatBRL(g.value)} − {formatBRL(owed)} ainda devidos ({g.financing_name})
                      </span>
                    )}
                    {g.financing_id && !withDebts && (
                      <span className="block text-xs text-zinc-500">
                        valor cheio; ainda faltam {formatBRL(g.financing_balance ?? 0)} do financiamento
                      </span>
                    )}
                  </span>
                  <span className="shrink-0 text-right">
                    <span className="block font-semibold tabular-nums">{formatBRL(net)}</span>
                    {owed > 0 && <span className="block text-xs text-zinc-500">já é seu</span>}
                  </span>
                </div>
                <div className="mt-1.5 flex h-1.5 overflow-hidden rounded-full bg-zinc-100" aria-hidden="true">
                  <div className="h-full bg-violet-500" style={{ width: `${Math.min(100, (Math.max(net, 0) / assets) * 100)}%` }} />
                  {owed > 0 && (
                    <div className="h-full bg-rose-200" style={{ width: `${Math.min(100, (owed / assets) * 100)}%` }} />
                  )}
                </div>
              </li>
            );
          })}
          {parts.filter((p) => p.key !== "goods" && p.key !== "debts").map((p) => (
            <li key={p.key}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="min-w-0">
                  <span className="font-medium text-zinc-800">{p.label}</span>
                  {p.detail && <span className="block truncate text-xs text-zinc-500">{p.detail}</span>}
                </span>
                <span className="shrink-0 font-semibold tabular-nums">{formatBRL(p.value)}</span>
              </div>
              <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-zinc-100" aria-hidden="true">
                <div className={`h-full rounded-full ${TONE[p.key]}`}
                  style={{ width: `${Math.min(100, (Number(p.value) / assets) * 100)}%` }} />
              </div>
            </li>
          ))}
        </ul>
        {withDebts && hasLinked && (
          <p className="mt-3 text-xs text-zinc-500">
            Nos bens financiados, a parte clara da barra é o que ainda falta pagar e já foi descontada do total.
          </p>
        )}
        <ul className="mt-4 space-y-1 text-xs text-zinc-500">
          {data.notes.map((n) => <li key={n}>{n}</li>)}
        </ul>
      </Card>

      <Card>
        <h2 className="text-base font-semibold">Evolução</h2>
        {points.length < 2 ? (
          <p className="mt-3 text-sm text-zinc-500">
            O Porquinho guarda uma foto do patrimônio por mês, sempre que você abre esta aba. A linha aparece a partir
            do segundo mês.
          </p>
        ) : (
          <div className="mt-3 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--color-zinc-100)" />
                <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={12} />
                <YAxis tickFormatter={(v) => formatCompactBRL(Number(v))} tickLine={false} axisLine={false} fontSize={12} width={64} />
                <Tooltip formatter={(v) => [formatBRL(Number(v)), "Patrimônio"]} />
                <Area type="monotone" dataKey="total" stroke="var(--chart-series-1)" strokeWidth={2}
                  fill="var(--chart-series-1)" fillOpacity={0.12} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>
      <InvestmentFlowsCard />
      <GoodsCard goods={data.goods} />
    </div>
  );
}
