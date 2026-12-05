"use client";

import { createContext, useContext, useEffect, useRef, useState, type FormEvent } from "react";

import { Sheet } from "@/components/sheet";
import { Alert, Button, Card, Field, SecondaryButton, Segmented, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatAmountInput, formatBRL, formatMonthShort, formatMoney, formatPercent, formatShortDate, parseAmount, todayISO, type Currency } from "@/lib/format";
import {
  useAddAddress,
  useAddWallet,
  useCryptoChains,
  useCryptoEntries,
  useCryptoPortfolio,
  useCryptoSales,
  useDeleteCryptoPeriod,
  useDeleteWallet,
  useSaveCryptoPeriod,
  useSetEntryCost,
  useSetNotSale,
  useSetSaleProceeds,
  useSyncStale,
  useSyncWallet,
} from "@/lib/queries";
import type {
  CryptoRealized,
  CryptoSale,
  AddressResult,
  CryptoAsset,
  CryptoPeriodAsset,
  CryptoPortfolio,
  CryptoSavedPeriod,
  CryptoTaxMonth,
  CryptoWallet,
} from "@/lib/types";

const CurrencyContext = createContext<Currency>("brl");
const CURRENCY_KEY = "porquinho:crypto-currency";

function useMoney() {
  const currency = useContext(CurrencyContext);
  return {
    currency,
    fmt: (value: string | number) => formatMoney(value, currency),
    pick: <T,>(brl: T, usd: T) => (currency === "usd" ? usd : brl),
  };
}

function formatQty(value: string) {
  const n = Number(value);
  return n.toLocaleString("pt-BR", { maximumFractionDigits: n < 1 ? 8 : 4 });
}

function shortAddress(address: string) {
  return address.length > 16 ? `${address.slice(0, 8)}…${address.slice(-6)}` : address;
}

function Pnl({ value, pct }: { value: string | null; pct?: string | null }) {
  const { fmt } = useMoney();
  if (value === null) return <span className="text-zinc-400">—</span>;
  const n = Number(value);
  const up = n >= 0;
  return (
    <span className="font-medium text-zinc-900">
      <span aria-hidden="true" style={{ color: up ? "var(--status-good)" : "var(--status-critical)" }}>
        {up ? "▲" : "▼"}
      </span>{" "}
      <span className="sr-only">{up ? "lucro de" : "prejuízo de"}</span>
      {fmt(Math.abs(n))}
      {pct !== undefined && pct !== null && <span className="ml-1 text-xs text-zinc-500">({formatPercent(Math.abs(Number(pct)), 1)})</span>}
    </span>
  );
}

function describeResult(r: AddressResult): { ok: boolean; text: string } {
  const found = r.checks.filter((c) => c.status === "found").map((c) => c.name);
  const already = r.checks.filter((c) => c.status === "already").map((c) => c.name);
  const failed = r.checks.filter((c) => c.status === "error" || c.status === "unavailable").map((c) => c.name);
  const parts: string[] = [];
  if (found.length) parts.push(`Encontrei movimentação em ${found.join(", ")} (${r.new_movements} movimentações lidas).`);
  else if (r.added.length) parts.push("Nenhuma movimentação ainda — vou acompanhar o endereço mesmo assim.");
  if (already.length) parts.push(`Já acompanhava: ${already.join(", ")}.`);
  if (!found.length && !r.added.length && !already.length) parts.push("Não encontrei movimentação nas redes verificadas.");
  if (failed.length) parts.push(`Não consegui verificar: ${failed.join(", ")}.`);
  const errors = Object.keys(r.sync_errors);
  if (errors.length) parts.push(`Falha ao ler o histórico em: ${errors.join(", ")}.`);
  return { ok: failed.length === 0 && errors.length === 0, text: parts.join(" ") };
}

function AddWallet() {
  const chains = useCryptoChains();
  const addAddress = useAddAddress();
  const addOne = useAddWallet();
  const [address, setAddress] = useState("");
  const [label, setLabel] = useState("");
  const [chain, setChain] = useState("");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const busy = addAddress.isPending || addOne.isPending;
  const evmCount = (chains.data ?? []).filter((c) => c.key !== "bitcoin" && c.available).length;

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMessage(null);
    if (!address.trim()) return;
    try {
      if (chain) {
        const result = await addOne.mutateAsync({ chain, address: address.trim(), label: label.trim() || null });
        setMessage(
          result.ok
            ? { ok: true, text: `Carteira adicionada: ${result.new_movements} movimentações lidas.` }
            : { ok: false, text: `Carteira salva, mas a leitura falhou: ${result.error}` },
        );
      } else {
        const result = await addAddress.mutateAsync({ address: address.trim(), label: label.trim() || null });
        setMessage(describeResult(result));
      }
      setAddress("");
      setLabel("");
    } catch (err) {
      setMessage({ ok: false, text: err instanceof ApiError ? err.message : "Não foi possível adicionar." });
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Adicionar carteira</h2>
      <p className="mt-1 text-xs text-zinc-500">
        🔒 Só o <strong>endereço público</strong>. Nunca informe chave privada ou frase de recuperação (seed) — o
        Porquinho jamais pede isso.
      </p>
      <form onSubmit={onSubmit} className="mt-3 space-y-3" noValidate>
        {message && (message.ok ? <p className="text-sm text-emerald-700">✓ {message.text}</p> : <Alert>{message.text}</Alert>)}
        <Field
          id="cw-address"
          label="Endereço (Bitcoin, xpub ou 0x…)"
          placeholder="bc1q…, zpub… ou 0x…"
          autoComplete="off"
          spellCheck={false}
          value={address}
          onChange={(e) => setAddress(e.target.value)}
          hint={chain ? undefined : `Endereços 0x são procurados em ${evmCount || "todas as"} redes EVM automaticamente. Na Trezor/Ledger, use a chave pública (xpub/zpub) da conta Bitcoin para ler todos os endereços de uma vez.`}
        />
        <Field id="cw-label" label="Apelido (opcional)" placeholder="Ex.: Ledger" maxLength={60} value={label} onChange={(e) => setLabel(e.target.value)} />
        <details className="text-sm">
          <summary className="cursor-pointer text-xs font-medium text-zinc-500">Escolher uma rede específica</summary>
          <div className="mt-2">
            <SelectField id="cw-chain" label="Rede" value={chain} onChange={(e) => setChain(e.target.value)}>
              <option value="">Procurar em todas (recomendado)</option>
              {(chains.data ?? []).map((c) => (
                <option key={c.key} value={c.key} disabled={!c.available}>
                  {c.name} ({c.native_symbol}){c.available ? "" : " — indisponível"}
                </option>
              ))}
            </SelectField>
          </div>
        </details>
        <Button type="submit" loading={busy} disabled={!address.trim()} className="w-full sm:w-auto">
          {busy ? (chain ? "Lendo a blockchain…" : "Procurando nas redes…") : "Adicionar e ler histórico"}
        </Button>
        {busy && !chain && <p className="text-xs text-zinc-500">Isso pode levar até um minuto na primeira vez.</p>}
      </form>
    </Card>
  );
}

function EntriesSheet({ asset, onClose }: { asset: string | null; onClose: () => void }) {
  const entries = useCryptoEntries(asset);
  const save = useSetEntryCost();
  const [editing, setEditing] = useState<string | null>(null);
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  return (
    <Sheet open={asset !== null} title={`Entradas de ${asset ?? ""}`} onClose={onClose}>
      <p className="text-sm text-zinc-500">
        Por padrão, cada entrada custa a cotação do dia em que chegou na carteira. Se você comprou antes (na
        corretora) e depois sacou, informe quanto pagou: o preço médio passa a usar esse valor.
      </p>
      {entries.isLoading ? (
        <div className="mt-3 h-20 animate-pulse rounded-xl bg-zinc-100" />
      ) : (
        <ul className="mt-3 divide-y divide-zinc-100">
          {(entries.data ?? []).map((e) => (
            <li key={e.id} className="py-2.5 text-sm">
              <div className="flex items-baseline justify-between gap-3">
                <span>
                  <span className="font-medium">{formatQty(e.quantity)}</span>
                  <span className="block text-xs text-zinc-500">
                    {formatShortDate(e.occurred_at.slice(0, 10))} · {e.chain}
                  </span>
                </span>
                <span className="text-right">
                  {e.manual ? (
                    <>
                      <span className="font-semibold">{formatBRL(e.cost_brl!)}</span>
                      <span className="block text-xs text-zinc-400 line-through">{e.day_cost_brl ? formatBRL(e.day_cost_brl) : ""}</span>
                    </>
                  ) : (
                    <span className="text-zinc-700">{e.day_cost_brl ? formatBRL(e.day_cost_brl) : "sem cotação"}</span>
                  )}
                </span>
              </div>
              {editing === e.id ? (
                <form
                  className="mt-2 flex flex-wrap items-end gap-2"
                  onSubmit={async (ev) => {
                    ev.preventDefault();
                    setError(null);
                    const amount = parseAmount(value);
                    if (!amount || amount <= 0) return setError("Informe quanto pagou.");
                    try {
                      await save.mutateAsync({ id: e.id, cost_brl: amount.toFixed(2) });
                      setEditing(null);
                    } catch (err) {
                      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
                    }
                  }}
                >
                  <div className="w-40">
                    <Field id={`cost-${e.id}`} label="Paguei (R$)" inputMode="decimal" value={value} onChange={(ev) => setValue(ev.target.value)} />
                  </div>
                  <Button type="submit" loading={save.isPending}>Salvar</Button>
                  <SecondaryButton type="button" onClick={() => setEditing(null)}>Cancelar</SecondaryButton>
                </form>
              ) : (
                <div className="mt-1 flex gap-3 text-xs">
                  <button type="button" className="font-medium text-brand-600" onClick={() => { setEditing(e.id); setValue(""); }}>
                    {e.manual ? "Alterar custo" : "Informar quanto paguei"}
                  </button>
                  {e.manual && (
                    <button type="button" className="text-zinc-500" onClick={() => save.mutate({ id: e.id, cost_brl: null })}>
                      Usar cotação do dia
                    </button>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {error && <div className="mt-2"><Alert>{error}</Alert></div>}
    </Sheet>
  );
}

function AssetsCard({ assets, otherTokens }: { assets: CryptoAsset[]; otherTokens: number }) {
  const { fmt, pick } = useMoney();
  const [entriesOf, setEntriesOf] = useState<string | null>(null);
  if (assets.length === 0) return null;
  return (
    <Card className="lg:col-span-2">
      <h2 className="text-base font-semibold">Posições</h2>
      <div className="relative mt-3 overflow-x-auto">
        <table className="w-full min-w-[560px] text-sm">
          <thead className="text-left text-xs text-zinc-500">
            <tr>
              <th className="py-2 pr-3 font-medium">Ativo</th>
              <th className="py-2 pr-3 text-right font-medium">Quantidade</th>
              <th className="py-2 pr-3 text-right font-medium">Preço médio</th>
              <th className="py-2 pr-3 text-right font-medium">Cotação</th>
              <th className="py-2 pr-3 text-right font-medium">Valor</th>
              <th className="py-2 text-right font-medium">Resultado</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-100">
            {assets.map((a) => (
              <tr key={a.asset}>
                <td className="py-2.5 pr-3 font-semibold">
                  {a.asset}
                  <button type="button" onClick={() => setEntriesOf(a.asset)} className="block text-xs font-normal text-brand-600">
                    entradas
                  </button>
                </td>
                <td className="py-2.5 pr-3 text-right">{formatQty(a.quantity)}</td>
                <td className="py-2.5 pr-3 text-right">
                  {pick(a.average_cost_brl, a.average_cost_usd) ? (
                    fmt(pick(a.average_cost_brl, a.average_cost_usd)!)
                  ) : (
                    <span className="text-xs text-zinc-400">sem histórico</span>
                  )}
                </td>
                <td className="py-2.5 pr-3 text-right">{pick(a.price_brl, a.price_usd) ? fmt(pick(a.price_brl, a.price_usd)!) : "—"}</td>
                <td className="py-2.5 pr-3 text-right font-medium">{pick(a.value_brl, a.value_usd) ? fmt(pick(a.value_brl, a.value_usd)!) : "—"}</td>
                <td className="py-2.5 text-right">
                  <Pnl value={pick(a.pnl_brl, a.pnl_usd)} pct={pick(a.pnl_pct, a.pnl_pct_usd)} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {assets.some((a) => !a.cost_complete) && (
        <p className="mt-2 text-xs text-zinc-500">
          “sem histórico”: faltou a cotação de alguma entrada (ex.: BNB com mais de 1 ano) ou o histórico on-chain está
          incompleto.
        </p>
      )}
      {otherTokens > 0 && (
        <p className="mt-2 text-xs text-zinc-500">
          {otherTokens} token(s) sem cotação (geralmente airdrops não solicitados) ficam fora dos totais.
        </p>
      )}
      <EntriesSheet asset={entriesOf} onClose={() => setEntriesOf(null)} />
    </Card>
  );
}

type Preset = "year" | "12m" | "all" | "custom";

function shiftISO(days: number) {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

function PeriodCard() {
  const [preset, setPreset] = useState<Preset>("year");
  const [from, setFrom] = useState(`${new Date().getFullYear()}-01-01`);
  const [to, setTo] = useState(todayISO());
  const range =
    preset === "year"
      ? { date_from: `${new Date().getFullYear()}-01-01`, date_to: todayISO() }
      : preset === "12m"
        ? { date_from: shiftISO(365), date_to: todayISO() }
        : preset === "all"
          ? { date_from: "2009-01-03", date_to: todayISO() }
          : { date_from: from, date_to: to };
  const portfolio = useCryptoPortfolio(range);
  const period = portfolio.data?.period;
  const [saving, setSaving] = useState(false);

  return (
    <Card className="lg:col-span-2">
      <h2 className="text-base font-semibold">Consulta rápida por período</h2>
      <p className="mt-0.5 text-sm text-zinc-500">
        Quanto você comprou e a que preço médio, só no período escolhido. Gostou? Salve para ver sempre.
      </p>
      <div className="mt-3 flex flex-wrap items-end gap-2">
        {(
          [
            ["year", "Este ano"],
            ["12m", "12 meses"],
            ["all", "Tudo"],
            ["custom", "Escolher datas"],
          ] as [Preset, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setPreset(key)}
            className={`rounded-xl border px-3 py-1.5 text-sm ${
              preset === key ? "border-brand-400 bg-brand-50 font-semibold text-brand-700" : "border-zinc-200 bg-white text-zinc-600"
            }`}
          >
            {label}
          </button>
        ))}
        {preset === "custom" && (
          <>
            <label className="text-xs font-medium text-zinc-600">
              De
              <input type="date" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} className="mt-1 block rounded-xl border border-zinc-200 px-3 py-1.5 text-sm" />
            </label>
            <label className="text-xs font-medium text-zinc-600">
              Até
              <input type="date" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} className="mt-1 block rounded-xl border border-zinc-200 px-3 py-1.5 text-sm" />
            </label>
          </>
        )}
        {!saving && (
          <button type="button" onClick={() => setSaving(true)} className="px-2 py-1.5 text-sm font-medium text-brand-600 hover:text-brand-700">
            Salvar este período
          </button>
        )}
      </div>
      {saving && (
        <PeriodForm
          key={`${range.date_from}-${range.date_to}`}
          initial={{ name: "", date_from: range.date_from, date_to: preset === "custom" && range.date_to !== todayISO() ? range.date_to : null }}
          onDone={() => setSaving(false)}
        />
      )}
      {!period || period.assets.length === 0 ? (
        <p className="py-6 text-center text-sm text-zinc-500">
          {portfolio.isFetching ? "Calculando…" : "Nenhuma compra neste período."}
        </p>
      ) : (
        <PeriodTable assets={period.assets} />
      )}
      <p className="mt-2 text-xs text-zinc-500">
        Conta como compra toda entrada na carteira (inclusive saques de corretora), pela cotação do dia. Transferências
        entre suas carteiras e movimentos suspeitos ficam de fora.
      </p>
    </Card>
  );
}

function PeriodTable({ assets }: { assets: CryptoPeriodAsset[] }) {
  const { fmt, pick, currency } = useMoney();
  return (
    <div className="relative mt-3 overflow-x-auto">
      <table className="w-full min-w-[520px] text-sm">
        <thead className="text-left text-xs text-zinc-500">
          <tr>
            <th className="py-2 pr-3 font-medium">Ativo</th>
            <th className="py-2 pr-3 text-right font-medium">Compras</th>
            <th className="py-2 pr-3 text-right font-medium">Qtd. comprada</th>
            <th className="py-2 pr-3 text-right font-medium">Investido</th>
            <th className="py-2 pr-3 text-right font-medium">Preço médio</th>
            <th className="py-2 text-right font-medium">Vendido/enviado</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-100">
          {assets.map((a) => (
            <tr key={a.asset}>
              <td className="py-2 pr-3 font-semibold">{a.asset}</td>
              <td className="py-2 pr-3 text-right">{a.buys}</td>
              <td className="py-2 pr-3 text-right">{formatQty(a.bought_quantity)}</td>
              <td className="py-2 pr-3 text-right">{pick(a.bought_brl, a.bought_usd) ? fmt(pick(a.bought_brl, a.bought_usd)!) : "—"}</td>
              <td className="py-2 pr-3 text-right font-medium">
                {pick(a.average_brl, a.average_usd) ? (
                  fmt(pick(a.average_brl, a.average_usd)!)
                ) : (
                  <span className="text-xs text-zinc-400">sem cotação</span>
                )}
                {currency === "brl" && a.average_usd && (
                  <span className="block text-xs font-normal text-zinc-500">{formatMoney(a.average_usd, "usd")}</span>
                )}
                {currency === "usd" && a.average_brl && (
                  <span className="block text-xs font-normal text-zinc-500">{formatMoney(a.average_brl, "brl")}</span>
                )}
              </td>
              <td className="py-2 text-right">{Number(a.sold_quantity) > 0 ? formatQty(a.sold_quantity) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function PeriodForm({
  initial,
  onDone,
}: {
  initial?: { id?: string; name: string; date_from: string; date_to: string | null };
  onDone: () => void;
}) {
  const save = useSaveCryptoPeriod();
  const [name, setName] = useState(initial?.name ?? "");
  const [from, setFrom] = useState(initial?.date_from ?? `${new Date().getFullYear()}-01-01`);
  const [ongoing, setOngoing] = useState(initial ? initial.date_to === null : true);
  const [to, setTo] = useState(initial?.date_to ?? todayISO());
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (!name.trim()) return setError("Dê um nome ao período (ex.: Acumulação 2022).");
    if (!ongoing && to < from) return setError("A data final precisa ser depois da inicial.");
    try {
      await save.mutateAsync({ id: initial?.id, name: name.trim(), date_from: from, date_to: ongoing ? null : to });
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar o período.");
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-3 space-y-3 rounded-xl bg-zinc-50 p-3">
      <Field id={`period-name-${initial?.id ?? "new"}`} label="Nome" placeholder="Acumulação 2022" value={name}
        maxLength={60} onChange={(e) => setName(e.target.value)} />
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-xs font-medium text-zinc-600">
          De
          <input type="date" value={from} onChange={(e) => e.target.value && setFrom(e.target.value)}
            className="mt-1 block rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-sm" />
        </label>
        <label className="text-xs font-medium text-zinc-600">
          Até
          <input type="date" value={to} min={from} disabled={ongoing} onChange={(e) => e.target.value && setTo(e.target.value)}
            className="mt-1 block rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-sm disabled:opacity-50" />
        </label>
        <label className="flex items-center gap-2 pb-2 text-sm text-zinc-700">
          <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={ongoing} onChange={(e) => setOngoing(e.target.checked)} />
          Em andamento (até hoje)
        </label>
      </div>
      {error && <Alert>{error}</Alert>}
      <div className="flex gap-2">
        <Button type="submit" loading={save.isPending}>Salvar período</Button>
        <SecondaryButton type="button" onClick={onDone}>Cancelar</SecondaryButton>
      </div>
    </form>
  );
}

function SavedPeriod({ period }: { period: CryptoSavedPeriod }) {
  const [editing, setEditing] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const remove = useDeleteCryptoPeriod();
  const { fmt, pick } = useMoney();
  const invested = period.assets.reduce((sum, a) => sum + Number(pick(a.bought_brl, a.bought_usd) ?? 0), 0);

  return (
    <section className="border-t border-zinc-100 pt-4 first:border-t-0 first:pt-0">
      <div className="flex flex-wrap items-start gap-2">
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold text-zinc-900">
            {period.name}
            {period.ongoing && (
              <span className="ml-2 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">em andamento</span>
            )}
          </h3>
          <p className="text-xs text-zinc-500">
            {formatShortDate(period.date_from)} → {period.ongoing ? "hoje" : formatShortDate(period.date_to)}
            {invested > 0 && ` · ${fmt(invested)} investidos`}
          </p>
        </div>
        {!editing && (
          <div className="flex gap-3 text-xs">
            <button type="button" className="text-zinc-500 hover:text-brand-700" onClick={() => setEditing(true)}>Editar</button>
            {confirm ? (
              <button type="button" className="font-medium text-red-600" disabled={remove.isPending}
                onClick={() => remove.mutate(period.id)}>Confirmar exclusão</button>
            ) : (
              <button type="button" className="text-zinc-400 hover:text-red-600" onClick={() => setConfirm(true)}>Excluir</button>
            )}
          </div>
        )}
      </div>
      {editing ? (
        <PeriodForm
          initial={{ id: period.id, name: period.name, date_from: period.date_from, date_to: period.ongoing ? null : period.date_to }}
          onDone={() => setEditing(false)}
        />
      ) : period.assets.length === 0 ? (
        <p className="py-3 text-sm text-zinc-500">Nenhuma compra neste período.</p>
      ) : (
        <PeriodTable assets={period.assets} />
      )}
    </section>
  );
}

function SavedPeriodsCard({ periods }: { periods: CryptoSavedPeriod[] }) {
  const [adding, setAdding] = useState(false);
  return (
    <Card className="lg:col-span-2">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold">Seus períodos de preço médio</h2>
          <p className="mt-0.5 text-sm text-zinc-500">
            Salve fases da sua estratégia (uma acumulação antiga, a atual…) para ver sempre o preço médio de cada uma.
          </p>
        </div>
        {!adding && <SecondaryButton onClick={() => setAdding(true)}>Novo período</SecondaryButton>}
      </div>
      {adding && <PeriodForm onDone={() => setAdding(false)} />}
      {periods.length === 0 && !adding ? (
        <p className="py-4 text-center text-sm text-zinc-500">Nenhum período salvo ainda.</p>
      ) : (
        <div className="mt-4 space-y-4">
          {periods.map((p) => <SavedPeriod key={p.id} period={p} />)}
        </div>
      )}
    </Card>
  );
}

function WarningsCard({ data }: { data: CryptoPortfolio }) {
  if (data.warnings.length === 0 && data.other_tokens === 0) return null;
  return (
    <Card className="lg:col-span-2">
      <h2 className="flex items-center gap-2 text-base font-semibold">
        <span aria-hidden="true" style={{ color: "var(--status-warning)" }}>▲</span> Alertas de segurança
      </h2>
      {data.warnings.length > 0 ? (
        <ul className="mt-2 divide-y divide-zinc-100">
          {data.warnings.slice(0, 10).map((w) => (
            <li key={`${w.tx_hash}-${w.kind}-${w.asset}`} className="py-2 text-sm">
              <p className="font-medium text-zinc-800">
                {w.kind === "lookalike_address" ? "Endereço imitando um seu" : `Token falso “${w.asset}”`}
                <span className="ml-2 text-xs font-normal text-zinc-500">{formatShortDate(w.date)} · {w.chain}</span>
              </p>
              <p className="text-xs text-zinc-600">{w.message}</p>
              {w.counterparty && (
                <p className="mt-0.5 break-all font-mono text-[11px] text-zinc-500">
                  {w.kind === "lookalike_address" ? "golpista: " : "contrato: "}
                  {w.counterparty}
                  {w.resembles && <> · imita: {w.resembles}</>}
                </p>
              )}
            </li>
          ))}
        </ul>
      ) : null}
      <p className="mt-2 text-xs text-zinc-500">
        Movimentos suspeitos não entram no preço médio.
        {data.other_tokens > 0 && ` ${data.other_tokens} token(s) desconhecido(s) (airdrops/spam) ficam fora dos totais — não tente vendê-los nem acessar sites que eles indicam.`}
      </p>
    </Card>
  );
}

/** Uma venda: preço de venda × custo médio, e o valor recebido de verdade (editável). */
function SaleRow({ s }: { s: CryptoSale }) {
  const setNotSale = useSetNotSale();
  const setProceeds = useSetSaleProceeds();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(s.informed && s.proceeds ? formatAmountInput(Number(s.proceeds)) : "");
  const gain = s.gain !== null ? Number(s.gain) : null;

  function save(e: FormEvent) {
    e.preventDefault();
    const v = value.trim() ? parseAmount(value) : null;
    if (value.trim() && (v === null || v <= 0)) return;
    setProceeds.mutate({ id: s.movement_id, proceeds_brl: v === null ? null : v.toFixed(2) },
      { onSuccess: () => setEditing(false) });
  }

  return (
    <li className="py-2.5 text-sm">
      <div className="flex items-baseline justify-between gap-3">
        <span>{formatShortDate(s.date.slice(0, 10))} · {formatQty(s.quantity)} {s.asset}</span>
        <span className="font-semibold tabular-nums">{s.proceeds ? formatBRL(s.proceeds) : "sem cotação"}</span>
      </div>
      <p className="text-xs text-zinc-500">
        {s.sale_price_brl ? `Vendido a ${formatBRL(s.sale_price_brl)}/${s.asset}` : "Preço de venda desconhecido"}
        {s.informed ? " (informado)" : " (cotação do dia)"}
        {" · "}custo médio {s.cost_price_brl ? `${formatBRL(s.cost_price_brl)}/${s.asset}` : "desconhecido"}
      </p>
      {gain !== null && (
        <p className="text-xs font-medium" style={{ color: gain >= 0 ? "var(--status-good)" : "var(--status-critical)" }}>
          {gain >= 0 ? "Lucro" : "Prejuízo"} de {formatBRL(Math.abs(gain))}
        </p>
      )}
      {s.counterparty && <p className="break-all font-mono text-[11px] text-zinc-500">para {s.counterparty}</p>}
      {editing ? (
        <form onSubmit={save} className="mt-2 flex items-end gap-2">
          <div className="flex-1">
            <Field id={`proceeds-${s.movement_id}`} label="Quanto você recebeu (R$)" inputMode="decimal"
              value={value} onChange={(e) => setValue(e.target.value)} placeholder="vazio = cotação do dia" />
          </div>
          <Button type="submit" loading={setProceeds.isPending}>Salvar</Button>
          <SecondaryButton type="button" onClick={() => setEditing(false)}>Cancelar</SecondaryButton>
        </form>
      ) : (
        <div className="mt-1 flex gap-4">
          <button type="button" onClick={() => setEditing(true)} className="text-xs font-medium text-brand-600">
            Informar quanto recebeu
          </button>
          <button type="button" disabled={setNotSale.isPending}
            onClick={() => setNotSale.mutate({ id: s.movement_id, not_sale: true })}
            className="text-xs font-medium text-zinc-500">
            Não foi venda
          </button>
        </div>
      )}
    </li>
  );
}

function SalesSheet({ month, asset, onClose }: { month: string | null; asset?: string | null; onClose: () => void }) {
  const sales = useCryptoSales(month, asset ?? null);
  const open = !!month || !!asset;
  const title = asset ? `Vendas de ${asset}` : month ? `Vendas de ${formatMonthShort(month)}` : "";
  return (
    <Sheet open={open} onClose={onClose} title={title}>
      <p className="text-sm text-zinc-600">
        Cada envio para um endereço que não é seu conta como venda, troca ou pagamento. O valor da venda é a cotação
        do dia; se você vendeu por outro valor, informe quanto recebeu. Se foi só para a sua conta numa corretora,
        marque como &quot;não foi venda&quot;.
      </p>
      {sales.isPending ? (
        <div className="mt-3 h-20 animate-pulse rounded-xl bg-zinc-100" />
      ) : (
        <ul className="mt-3 divide-y divide-zinc-100">
          {(sales.data ?? []).map((s) => <SaleRow key={s.movement_id} s={s} />)}
        </ul>
      )}
    </Sheet>
  );
}

/** Lucro realizado: preço médio de venda de cada ativo comparado ao custo médio. */
function RealizedCard({ realized }: { realized: CryptoRealized[] }) {
  const [assetOf, setAssetOf] = useState<string | null>(null);
  if (realized.length === 0) return null;
  return (
    <Card className="lg:col-span-2">
      <h2 className="text-base font-semibold">Vendas e lucro realizado</h2>
      <p className="mt-0.5 text-sm text-zinc-500">
        Preço médio pelo qual você vendeu cada ativo, comparado ao custo médio do que saiu.
      </p>
      <div className="relative mt-3 overflow-x-auto">
        <table className="w-full min-w-[560px] text-sm">
          <thead className="text-left text-xs text-zinc-500">
            <tr>
              <th className="py-2 pr-3 font-medium">Ativo</th>
              <th className="py-2 pr-3 text-right font-medium">Vendido</th>
              <th className="py-2 pr-3 text-right font-medium">Preço médio de venda</th>
              <th className="py-2 pr-3 text-right font-medium">Custo médio</th>
              <th className="py-2 text-right font-medium">Lucro</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-100">
            {realized.map((r) => (
              <tr key={r.asset}>
                <td className="py-2.5 pr-3 font-semibold">
                  {r.asset}
                  <button type="button" onClick={() => setAssetOf(r.asset)} className="block text-xs font-normal text-brand-600">
                    {r.sales} venda{r.sales === 1 ? "" : "s"}
                  </button>
                </td>
                <td className="py-2.5 pr-3 text-right">{formatQty(r.quantity)}</td>
                <td className="py-2.5 pr-3 text-right">{r.average_sale_brl ? formatBRL(r.average_sale_brl) : "—"}</td>
                <td className="py-2.5 pr-3 text-right">{r.average_cost_brl ? formatBRL(r.average_cost_brl) : "—"}</td>
                <td className="py-2.5 text-right">
                  {r.gain_brl ? <Pnl value={r.gain_brl} pct={r.gain_pct} /> : <span className="text-xs text-zinc-400">sem custo</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {realized.some((r) => !r.complete) && (
        <p className="mt-2 text-xs text-zinc-500">
          Algumas vendas ficaram de fora do lucro: faltou a cotação do dia ou o custo das entradas.
        </p>
      )}
      <SalesSheet month={null} asset={assetOf} onClose={() => setAssetOf(null)} />
    </Card>
  );
}

function TaxCard({ months }: { months: CryptoTaxMonth[] }) {
  const [open, setOpen] = useState<string | null>(null);
  if (months.length === 0) return null;
  const recent = [...months].reverse().slice(0, 12);
  return (
    <Card className="lg:col-span-2">
      <h2 className="text-base font-semibold">Imposto sobre vendas</h2>
      <p className="mt-0.5 text-sm text-zinc-500">
        Se o total vendido no mês (todas as criptos) passa de R$ 35 mil, o ganho do mês paga 15% (DARF 4600, até o
        último dia útil do mês seguinte). Até R$ 35 mil, é isento.
      </p>
      <ul className="mt-3 divide-y divide-zinc-100">
        {recent.map((m) => (
          <li key={m.month}>
            <button type="button" onClick={() => setOpen(m.month)}
              className="flex w-full items-baseline justify-between gap-3 py-2.5 text-left text-sm">
              <span>
                <span className="font-medium">{formatMonthShort(m.month)}</span>
                <span className="block text-xs text-zinc-500">
                  {m.operations} saída(s) · vendido {formatBRL(m.sales)} · ganho {formatBRL(m.gain)}
                  {m.incomplete && " · parte sem custo"}
                </span>
              </span>
              <span className="shrink-0 text-right">
                {m.exempt ? (
                  <span className="text-xs font-medium text-emerald-700">Isento</span>
                ) : (
                  <>
                    <span className="block font-semibold tabular-nums">{formatBRL(m.tax)}</span>
                    {m.due_date && <span className="text-xs text-zinc-500">até {formatShortDate(m.due_date)}</span>}
                  </>
                )}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-zinc-500">
        Estimativa. Corretora no exterior segue outra regra (sem isenção, apuração anual).
      </p>
      <SalesSheet month={open} onClose={() => setOpen(null)} />
    </Card>
  );
}

function WalletRow({ wallet }: { wallet: CryptoWallet }) {
  const { fmt, pick } = useMoney();
  const sync = useSyncWallet();
  const remove = useDeleteWallet();
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(full = false) {
    setError(null);
    try {
      const result = await sync.mutateAsync({ id: wallet.id, full });
      if (!result.ok) setError(result.error);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Falha ao sincronizar.");
    }
  }

  const visible = wallet.balances.filter((b) => b.priced);
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-start gap-2">
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">
            {wallet.chain_name}{" "}
            <a
              href={wallet.explorer_url}
              target="_blank"
              rel="noreferrer"
              className="text-xs font-normal text-zinc-500 hover:text-brand-700"
            >
              explorador ↗
            </a>
          </p>
        </div>
        <span className="text-sm font-semibold">
          {pick(wallet.value_brl, wallet.value_usd) ? fmt(pick(wallet.value_brl, wallet.value_usd)!) : "—"}
        </span>
      </div>
      {visible.length > 0 && (
        <p className="mt-1 text-xs text-zinc-600">
          {visible.map((b) => `${formatQty(b.quantity)} ${b.asset}`).join(" · ")}
        </p>
      )}
      <p className="mt-1 text-xs text-zinc-400">
        {wallet.last_synced_at
          ? `Atualizada em ${new Date(wallet.last_synced_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}`
          : "Nunca sincronizada"}
      </p>
      {(error ?? wallet.last_sync_error) && (
        <p className="mt-1 text-xs text-red-600">⚠ {error ?? wallet.last_sync_error}</p>
      )}
      {wallet.native_mismatch && (
        <p className="mt-1 text-xs text-amber-700">
          ! O saldo calculado pelo histórico difere do saldo na rede ({wallet.reported_native_balance}). Tente “Reler
          tudo”.
        </p>
      )}
      <div className="mt-2 flex flex-wrap gap-2">
        <SecondaryButton onClick={() => run(false)} disabled={sync.isPending} className="px-2.5 py-1 text-xs">
          {sync.isPending ? "Sincronizando…" : "Sincronizar"}
        </SecondaryButton>
        <SecondaryButton onClick={() => run(true)} disabled={sync.isPending} className="px-2.5 py-1 text-xs">
          Reler tudo
        </SecondaryButton>
        <button
          type="button"
          onClick={() => (confirm ? remove.mutate(wallet.id) : setConfirm(true))}
          className={`rounded-lg px-2.5 py-1 text-xs ${confirm ? "bg-red-600 text-white" : "text-zinc-500 hover:bg-zinc-100"}`}
        >
          {confirm ? "Confirmar remoção" : "Remover"}
        </button>
      </div>
    </li>
  );
}

function AddressGroup({ address, wallets }: { address: string; wallets: CryptoWallet[] }) {
  const discover = useAddAddress();
  const [message, setMessage] = useState<string | null>(null);
  const { fmt, pick } = useMoney();
  const total = wallets.reduce((sum, w) => sum + Number(pick(w.value_brl, w.value_usd) ?? 0), 0);
  const label = wallets.find((w) => w.label)?.label;
  return (
    <div className="rounded-xl border border-zinc-100 p-3">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">{label ?? shortAddress(address)}</p>
          <p className="truncate font-mono text-xs text-zinc-500">{shortAddress(address)} · {wallets.length} rede(s)</p>
        </div>
        <span className="shrink-0 text-sm font-semibold">{fmt(total)}</span>
      </div>
      <ul className="divide-y divide-zinc-100">
        {wallets.map((w) => (
          <WalletRow key={w.id} wallet={w} />
        ))}
      </ul>
      {address.startsWith("0x") && (
        <div className="mt-1">
          <button
            type="button"
            disabled={discover.isPending}
            onClick={async () => {
              setMessage(null);
              try {
                setMessage(describeResult(await discover.mutateAsync({ address, label: label ?? null })).text);
              } catch (err) {
                setMessage(err instanceof ApiError ? err.message : "Falha ao procurar.");
              }
            }}
            className="text-xs font-medium text-brand-600"
          >
            {discover.isPending ? "Procurando…" : "Procurar em outras redes"}
          </button>
          {message && <p className="mt-1 text-xs text-zinc-600">{message}</p>}
        </div>
      )}
    </div>
  );
}

export function CryptoPanel() {
  const [currency, setCurrency] = useState<Currency>("brl");
  useEffect(() => {
    try {
      const saved = localStorage.getItem(CURRENCY_KEY);
      if (saved === "usd" || saved === "brl") setCurrency(saved);
    } catch {
      /* armazenamento indisponível */
    }
  }, []);
  function chooseCurrency(next: Currency) {
    setCurrency(next);
    try {
      localStorage.setItem(CURRENCY_KEY, next);
    } catch {
      /* ignora */
    }
  }
  return (
    <CurrencyContext.Provider value={currency}>
      <CryptoContent currency={currency} onCurrency={chooseCurrency} />
    </CurrencyContext.Provider>
  );
}

function CryptoContent({ currency, onCurrency }: { currency: Currency; onCurrency: (c: Currency) => void }) {
  const portfolio = useCryptoPortfolio();
  const syncStale = useSyncStale();
  const started = useRef(false);
  const data = portfolio.data;
  const hasWallets = (data?.wallets.length ?? 0) > 0;

  // Sincroniza só por interação: ao abrir a aba (uma vez), e apenas o que está desatualizado.
  useEffect(() => {
    if (!hasWallets || started.current) return;
    started.current = true;
    syncStale.mutate();
  }, [hasWallets, syncStale]);

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {data && data.wallets.length > 0 && (
        <Card className="lg:col-span-2">
          <div className="flex items-start justify-between gap-3">
            <p className="text-xs font-medium text-zinc-500">
              Total em cripto
              {syncStale.isPending && <span className="ml-2 text-brand-700">Atualizando carteiras…</span>}
            </p>
            <div className="w-28 shrink-0">
              <Segmented<Currency>
                label="Moeda"
                value={currency}
                onChange={onCurrency}
                options={[
                  { value: "brl", label: "R$" },
                  { value: "usd", label: "US$" },
                ]}
              />
            </div>
          </div>
          <p className="mt-1 text-3xl font-semibold tracking-tight">
            {formatMoney(currency === "usd" ? data.value_usd : data.value_brl, currency)}
          </p>
          <p className="mt-1 text-sm text-zinc-600">
            Custo {formatMoney(currency === "usd" ? data.cost_usd : data.cost_brl, currency)} · resultado{" "}
            <Pnl value={currency === "usd" ? data.pnl_usd : data.pnl_brl} />
          </p>
          {currency === "usd" && (
            <p className="mt-1 text-xs text-zinc-500">Em dólar, o custo usa a cotação em US$ do dia de cada compra.</p>
          )}
          {!data.prices_available && (
            <p className="mt-2 text-xs text-amber-700">! Cotação atual indisponível no momento — tente de novo em instantes.</p>
          )}
        </Card>
      )}

      {data && <AssetsCard assets={data.assets} otherTokens={data.other_tokens} />}

      {data && data.wallets.length > 0 && <SavedPeriodsCard periods={data.saved_periods ?? []} />}

      {data && data.wallets.length > 0 && <PeriodCard />}

      {data && <RealizedCard realized={data.realized ?? []} />}
      {data && <TaxCard months={data.tax_months ?? []} />}

      {data && <WarningsCard data={data} />}

      <AddWallet />

      <Card>
        <h2 className="text-base font-semibold">Carteiras</h2>
        {portfolio.isPending ? (
          <div className="mt-3 h-20 animate-pulse rounded-xl bg-zinc-100" />
        ) : data && data.wallets.length > 0 ? (
          <div className="mt-1 space-y-4">
            {Object.entries(
              data.wallets.reduce<Record<string, CryptoWallet[]>>((acc, w) => {
                (acc[w.address] ??= []).push(w);
                return acc;
              }, {}),
            ).map(([address, group]) => (
              <AddressGroup key={address} address={address} wallets={group} />
            ))}
          </div>
        ) : (
          <p className="mt-3 text-sm text-zinc-500">Nenhuma carteira ainda. Adicione um endereço público ao lado.</p>
        )}
        <p className="mt-4 text-xs leading-relaxed text-zinc-500">
          Preço médio = custo médio ponderado (cotação do dia em US$; em reais, × dólar PTAX do dia). Transferências entre carteiras
          cadastradas aqui não contam como compra/venda; pontes entre redes e corretoras contam. As carteiras são
          atualizadas quando você abre esta aba (se a última leitura tiver mais de 1 hora) ou ao tocar em Sincronizar.
        </p>
      </Card>
    </div>
  );
}
