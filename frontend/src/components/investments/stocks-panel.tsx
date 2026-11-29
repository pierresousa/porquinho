"use client";

import { useState, type FormEvent } from "react";

import { B3Import } from "@/components/investments/b3-import";
import { Alert, Button, Card, Field, Segmented, SecondaryButton, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatBRL, formatMonthShort, formatPercent, formatShortDate, parseAmount, todayISO } from "@/lib/format";
import {
  lookupTicker,
  useAddStockIncome,
  useAddStockTrade,
  useDeleteStockIncome,
  useDeleteStockTrade,
  useRefreshStocks,
  useStocks,
} from "@/lib/queries";
import type { StockAssetType, StocksOverview } from "@/lib/types";

const TYPE_LABEL: Record<StockAssetType, string> = { acao: "Ação", fii: "FII", etf: "ETF", bdr: "BDR" };
const INCOME_LABEL = { dividendo: "Dividendo", jcp: "JCP", rendimento: "Rendimento (FII)" } as const;
type View = "posicoes" | "operacoes" | "proventos" | "ir";

function qty(value: string) {
  return Number(value).toLocaleString("pt-BR", { maximumFractionDigits: 6 });
}

function Signed({ value, pct }: { value: string | null; pct?: string | null }) {
  if (value === null) return <span className="text-zinc-400">—</span>;
  const n = Number(value);
  const up = n >= 0;
  return (
    <span className="whitespace-nowrap font-medium text-zinc-900">
      <span aria-hidden="true" style={{ color: up ? "var(--status-good)" : "var(--status-critical)" }}>
        {up ? "▲" : "▼"}
      </span>{" "}
      <span className="sr-only">{up ? "ganho de" : "perda de"}</span>
      {formatBRL(Math.abs(n))}
      {pct != null && <span className="ml-1 text-xs text-zinc-500">({formatPercent(Math.abs(Number(pct)), 1)})</span>}
    </span>
  );
}

function ExemptionMeter({ data }: { data: StocksOverview }) {
  const sold = Number(data.month_sales_acoes);
  const ratio = sold / 20000;
  const tone = ratio > 1 ? "critical" : ratio >= 0.85 ? "warning" : "good";
  const color = `var(--status-${tone})`;
  const text =
    tone === "critical"
      ? "Passou do limite: o lucro de ações deste mês é tributável."
      : tone === "warning"
        ? `Perto do limite: ainda dá para vender ${formatBRL(data.exemption_left)} sem perder a isenção.`
        : `Ainda dá para vender ${formatBRL(data.exemption_left)} em ações este mês com lucro isento.`;
  return (
    <div className="mt-4 rounded-xl bg-zinc-50 p-3">
      <div className="flex justify-between text-xs text-zinc-600">
        <span>Vendas de ações neste mês</span>
        <span>
          {formatBRL(sold)} de {formatBRL(20000)}
        </span>
      </div>
      <div className="mt-1.5 h-2 rounded-full bg-zinc-200" role="progressbar" aria-label="Uso do limite de isenção" aria-valuenow={Math.round(ratio * 100)} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-full rounded-full" style={{ width: `${Math.min(ratio, 1) * 100}%`, backgroundColor: color }} />
      </div>
      <p className="mt-1.5 flex items-center gap-1.5 text-xs text-zinc-700">
        <span aria-hidden="true" style={{ color }}>
          {tone === "good" ? "●" : "▲"}
        </span>
        {text}
      </p>
    </div>
  );
}

function TradeForm({ onDone }: { onDone: () => void }) {
  const add = useAddStockTrade();
  const [side, setSide] = useState<"buy" | "sell" | "split">("buy");
  const [ticker, setTicker] = useState("");
  const [type, setType] = useState<StockAssetType>("acao");
  const [name, setName] = useState<string | null>(null);
  const [date, setDate] = useState(todayISO());
  const [quantity, setQuantity] = useState("");
  const [price, setPrice] = useState("");
  const [fees, setFees] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function check() {
    if (!ticker.trim()) return;
    try {
      const info = await lookupTicker(ticker.trim());
      setTicker(info.ticker);
      setType(info.suggested_type);
      setName(info.name ? `${info.name}${info.price ? ` · ${formatBRL(info.price)}` : ""}` : "Cotação não encontrada agora");
    } catch (err) {
      setName(null);
      setError(err instanceof ApiError ? err.message : null);
    }
  }

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const q = Number(quantity.replace(",", "."));
    const p = side === "split" ? 0 : parseAmount(price);
    if (!ticker.trim()) return setError("Informe o código (ex.: PETR4).");
    if (!Number.isFinite(q) || q <= 0) return setError(side === "split" ? "Informe o fator (ex.: 2 para 1→2)." : "Informe a quantidade.");
    if (side !== "split" && (!p || p <= 0)) return setError("Informe o preço por ação.");
    try {
      await add.mutateAsync({
        ticker: ticker.trim(),
        asset_type: type,
        side,
        date,
        quantity: String(q),
        price: (p ?? 0).toFixed(4),
        fees: (parseAmount(fees) ?? 0).toFixed(2),
        note: null,
      });
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-3 space-y-3 rounded-xl bg-zinc-50 p-3.5" noValidate>
      {error && <Alert>{error}</Alert>}
      <Segmented
        label="Operação"
        value={side}
        onChange={setSide}
        options={[
          { value: "buy", label: "Compra" },
          { value: "sell", label: "Venda" },
          { value: "split", label: "Desdobramento" },
        ]}
      />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <Field id="st-ticker" label="Código" placeholder="PETR4" value={ticker} autoComplete="off" onChange={(e) => setTicker(e.target.value.toUpperCase())} onBlur={check} />
        <SelectField id="st-type" label="Tipo" value={type} onChange={(e) => setType(e.target.value as StockAssetType)}>
          {(Object.keys(TYPE_LABEL) as StockAssetType[]).map((t) => (
            <option key={t} value={t}>
              {TYPE_LABEL[t]}
            </option>
          ))}
        </SelectField>
        <Field id="st-date" label="Data" type="date" max={todayISO()} value={date} onChange={(e) => setDate(e.target.value)} />
        <Field
          id="st-qty"
          label={side === "split" ? "Fator (1 vira…)" : "Quantidade"}
          inputMode="decimal"
          placeholder={side === "split" ? "2 (ou 0,1 p/ grupamento)" : "100"}
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
        />
        {side !== "split" && (
          <>
            <Field id="st-price" label="Preço por ação (R$)" inputMode="decimal" placeholder="0,00" value={price} onChange={(e) => setPrice(e.target.value)} />
            <Field id="st-fees" label="Custos (R$)" hint="Corretagem + taxas B3" inputMode="decimal" placeholder="0,00" value={fees} onChange={(e) => setFees(e.target.value)} />
          </>
        )}
      </div>
      {name && <p className="text-xs text-zinc-500">{name}</p>}
      <div className="flex gap-2">
        <Button type="submit" loading={add.isPending}>
          Salvar
        </Button>
        <button type="button" onClick={onDone} className="px-3 text-sm text-zinc-500">
          Cancelar
        </button>
      </div>
    </form>
  );
}

function IncomeForm({ tickers, onDone }: { tickers: string[]; onDone: () => void }) {
  const add = useAddStockIncome();
  const [ticker, setTicker] = useState(tickers[0] ?? "");
  const [kind, setKind] = useState<"dividendo" | "jcp" | "rendimento">("dividendo");
  const [date, setDate] = useState(todayISO());
  const [amount, setAmount] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const value = parseAmount(amount);
    if (!ticker.trim()) return setError("Informe o código.");
    if (!value || value <= 0) return setError("Informe o valor recebido.");
    try {
      await add.mutateAsync({ ticker: ticker.trim(), kind, date, amount: value.toFixed(2), note: null });
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-3 space-y-3 rounded-xl bg-zinc-50 p-3.5" noValidate>
      {error && <Alert>{error}</Alert>}
      <div className="grid grid-cols-2 gap-3">
        <Field id="in-ticker" label="Código" list="in-tickers" value={ticker} onChange={(e) => setTicker(e.target.value.toUpperCase())} />
        <datalist id="in-tickers">
          {tickers.map((t) => (
            <option key={t} value={t} />
          ))}
        </datalist>
        <SelectField id="in-kind" label="Tipo" value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>
          {Object.entries(INCOME_LABEL).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </SelectField>
        <Field id="in-date" label="Data do crédito" type="date" max={todayISO()} value={date} onChange={(e) => setDate(e.target.value)} />
        <Field id="in-amount" label="Valor líquido (R$)" inputMode="decimal" placeholder="0,00" value={amount} onChange={(e) => setAmount(e.target.value)} />
      </div>
      <p className="text-xs text-zinc-500">JCP já vem com 15% de IR descontado na fonte — informe o valor que caiu na conta.</p>
      <div className="flex gap-2">
        <Button type="submit" loading={add.isPending}>
          Salvar
        </Button>
        <button type="button" onClick={onDone} className="px-3 text-sm text-zinc-500">
          Cancelar
        </button>
      </div>
    </form>
  );
}

export function StocksPanel() {
  const stocks = useStocks();
  const refresh = useRefreshStocks();
  const removeTrade = useDeleteStockTrade();
  const removeIncome = useDeleteStockIncome();
  const [view, setView] = useState<View>("posicoes");
  const [form, setForm] = useState<"trade" | "income" | "b3" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const data = stocks.data;

  if (stocks.isPending) return <div className="h-48 animate-pulse rounded-2xl bg-zinc-200/60" />;
  if (!data) return <Alert>Não foi possível carregar a carteira.</Alert>;

  const empty = data.trades.length === 0;
  const maxAlloc = Math.max(...data.allocation.map((a) => Number(a.value)), 1);

  async function remove(fn: () => Promise<unknown>) {
    setError(null);
    try {
      await fn();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível excluir.");
    }
  }

  return (
    <div className="space-y-4">
      {empty && (!form || form === "b3") ? (
        <Card>
          <h2 className="text-base font-semibold">Ações, FIIs, ETFs e BDRs</h2>
          <ul className="mt-2 space-y-1.5 text-sm text-zinc-600">
            <li>• <strong>Preço médio</strong> calculado como a Receita pede (com corretagem e taxas).</li>
            <li>• <strong>Cotação</strong> da B3 (atraso de ~15 min) e resultado de cada ativo.</li>
            <li>• <strong>Proventos</strong>: dividendos, JCP e rendimentos de FII, com yield sobre o custo.</li>
            <li>• <strong>Imposto de renda</strong>: controle da isenção de R$ 20 mil/mês, prejuízos a compensar e DARF estimado.</li>
          </ul>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button type="button" onClick={() => setForm("b3")}>Importar da B3</Button>
            <SecondaryButton type="button" onClick={() => setForm("trade")}>Registrar compra à mão</SecondaryButton>
          </div>
          {form === "b3" && <B3Import onDone={() => setForm(null)} />}
        </Card>
      ) : (
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-xs font-medium text-zinc-500">Patrimônio em bolsa</p>
              <p className="mt-1 text-3xl font-semibold tracking-tight">{formatBRL(data.value)}</p>
              <p className="mt-1 text-sm text-zinc-600">
                Custo {formatBRL(data.cost)} · resultado <Signed value={data.result} pct={data.result_pct} />
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="button" onClick={() => setForm("trade")}>
                + Operação
              </Button>
              <SecondaryButton type="button" onClick={() => setForm("income")}>
                + Provento
              </SecondaryButton>
              <SecondaryButton type="button" onClick={() => setForm("b3")}>
                Importar da B3
              </SecondaryButton>
            </div>
          </div>
          <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div>
              <dt className="text-xs text-zinc-500">Lucro realizado no ano</dt>
              <dd className="font-semibold">
                <Signed value={data.realized_year} />
              </dd>
            </div>
            <div>
              <dt className="text-xs text-zinc-500">Proventos (12 meses)</dt>
              <dd className="font-semibold">{formatBRL(data.incomes_12m)}</dd>
            </div>
            <div>
              <dt className="text-xs text-zinc-500">Cotações</dt>
              <dd className="text-sm">
                {data.quotes_as_of
                  ? new Date(data.quotes_as_of).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })
                  : "—"}{" "}
                <button type="button" className="text-xs font-medium text-brand-600" disabled={refresh.isPending} onClick={() => refresh.mutate()}>
                  {refresh.isPending ? "atualizando…" : "atualizar"}
                </button>
              </dd>
            </div>
          </dl>
          {data.quotes_missing.length > 0 && (
            <p className="mt-2 text-xs text-amber-700">Sem cotação agora para: {data.quotes_missing.join(", ")}.</p>
          )}
          <ExemptionMeter data={data} />
          {form === "trade" && <TradeForm onDone={() => setForm(null)} />}
          {form === "b3" && <B3Import onDone={() => setForm(null)} />}
          {form === "income" && <IncomeForm tickers={data.positions.map((p) => p.ticker)} onDone={() => setForm(null)} />}
        </Card>
      )}
      {empty && form === "trade" && (
        <Card>
          <h2 className="text-base font-semibold">Primeira compra</h2>
          <TradeForm onDone={() => setForm(null)} />
        </Card>
      )}

      {!empty && (
        <>
          <div className="w-full sm:w-auto">
            <Segmented
              label="Seção"
              value={view}
              onChange={setView}
              options={[
                { value: "posicoes", label: "Posições" },
                { value: "operacoes", label: "Operações" },
                { value: "proventos", label: "Proventos" },
                { value: "ir", label: "IR" },
              ]}
            />
          </div>
          {error && <Alert>{error}</Alert>}

          {view === "posicoes" && (
            <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
              <Card>
                <h2 className="text-base font-semibold">Posições</h2>
                {data.positions.length === 0 ? (
                  <p className="py-6 text-center text-sm text-zinc-500">Nenhuma posição aberta.</p>
                ) : (
                  <div className="relative mt-3 overflow-x-auto">
                    <table className="w-full min-w-[640px] text-sm">
                      <thead className="text-left text-xs text-zinc-500">
                        <tr>
                          <th className="py-2 pr-3 font-medium">Ativo</th>
                          <th className="py-2 pr-3 text-right font-medium">Qtd.</th>
                          <th className="py-2 pr-3 text-right font-medium">Preço médio</th>
                          <th className="py-2 pr-3 text-right font-medium">Cotação</th>
                          <th className="py-2 pr-3 text-right font-medium">Valor</th>
                          <th className="py-2 pr-3 text-right font-medium">Resultado</th>
                          <th className="py-2 text-right font-medium">Peso</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-100">
                        {data.positions.map((p) => (
                          <tr key={p.ticker}>
                            <td className="py-2 pr-3">
                              <span className="font-semibold">{p.ticker}</span>{" "}
                              <span className="rounded bg-zinc-100 px-1 text-[10px] font-semibold uppercase text-zinc-600">{TYPE_LABEL[p.asset_type]}</span>
                              {p.name && <span className="block max-w-[180px] truncate text-xs text-zinc-500">{p.name}</span>}
                            </td>
                            <td className="py-2 pr-3 text-right">{qty(p.quantity)}</td>
                            <td className="py-2 pr-3 text-right">{formatBRL(p.average_price)}</td>
                            <td className="py-2 pr-3 text-right">
                              {p.price ? formatBRL(p.price) : "—"}
                              {p.day_change_pct && (
                                <span className="block text-xs text-zinc-500">
                                  {Number(p.day_change_pct) >= 0 ? "+" : "−"}
                                  {formatPercent(Math.abs(Number(p.day_change_pct)), 1)} hoje
                                </span>
                              )}
                            </td>
                            <td className="py-2 pr-3 text-right font-medium">{p.value ? formatBRL(p.value) : "—"}</td>
                            <td className="py-2 pr-3 text-right">
                              <Signed value={p.result} pct={p.result_pct} />
                            </td>
                            <td className="py-2 text-right">{formatPercent(p.weight, 1)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
              <Card>
                <h2 className="text-base font-semibold">Alocação</h2>
                <ul className="mt-3 space-y-3">
                  {data.allocation.map((a) => (
                    <li key={a.asset_type}>
                      <div className="flex justify-between text-sm">
                        <span>{TYPE_LABEL[a.asset_type]}</span>
                        <span className="font-medium">
                          {formatBRL(a.value)} <span className="text-xs text-zinc-500">{formatPercent(a.weight)}</span>
                        </span>
                      </div>
                      <div className="mt-1 h-2 rounded-full bg-zinc-100">
                        <div className="h-full rounded-full bg-[var(--chart-series-1)]" style={{ width: `${(Number(a.value) / maxAlloc) * 100}%` }} />
                      </div>
                    </li>
                  ))}
                </ul>
              </Card>
            </div>
          )}

          {view === "operacoes" && (
            <Card>
              <h2 className="text-base font-semibold">Operações</h2>
              <ul className="mt-2 divide-y divide-zinc-100">
                {data.trades.map((t) => (
                  <li key={t.id} className="flex items-center gap-3 py-2 text-sm">
                    <span className="w-12 shrink-0 text-xs text-zinc-500">{formatShortDate(t.date)}</span>
                    <span className="min-w-0 flex-1 truncate">
                      <strong>{t.side === "buy" ? "Compra" : t.side === "sell" ? "Venda" : "Desdobramento"}</strong> {t.ticker} ·{" "}
                      {t.side === "split" ? `fator ${qty(t.quantity)}` : `${qty(t.quantity)} × ${formatBRL(t.price)}`}
                    </span>
                    {t.side !== "split" && <span className="shrink-0 font-medium">{formatBRL(t.total)}</span>}
                    <button type="button" aria-label="Excluir operação" onClick={() => remove(() => removeTrade.mutateAsync(t.id))} className="rounded-lg px-2 py-1 text-zinc-400 hover:bg-red-50 hover:text-red-600">
                      ×
                    </button>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {view === "proventos" && (
            <Card>
              <h2 className="text-base font-semibold">Proventos</h2>
              {Object.keys(data.incomes_by_year).length > 0 && (
                <p className="mt-1 text-sm text-zinc-600">
                  {Object.entries(data.incomes_by_year)
                    .sort(([a], [b]) => Number(b) - Number(a))
                    .map(([year, total]) => `${year}: ${formatBRL(total)}`)
                    .join(" · ")}
                </p>
              )}
              {data.incomes.length === 0 ? (
                <p className="py-6 text-center text-sm text-zinc-500">Nenhum provento registrado. Use “+ Provento”.</p>
              ) : (
                <ul className="mt-2 divide-y divide-zinc-100">
                  {data.incomes.map((i) => (
                    <li key={i.id} className="flex items-center gap-3 py-2 text-sm">
                      <span className="w-12 shrink-0 text-xs text-zinc-500">{formatShortDate(i.date)}</span>
                      <span className="min-w-0 flex-1 truncate">
                        {INCOME_LABEL[i.kind]} · <strong>{i.ticker}</strong>
                      </span>
                      <span className="shrink-0 font-medium">{formatBRL(i.amount)}</span>
                      <button type="button" aria-label="Excluir provento" onClick={() => remove(() => removeIncome.mutateAsync(i.id))} className="rounded-lg px-2 py-1 text-zinc-400 hover:bg-red-50 hover:text-red-600">
                        ×
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          )}

          {view === "ir" && (
            <Card>
              <h2 className="text-base font-semibold">Imposto de renda mês a mês</h2>
              {data.tax_months.length === 0 ? (
                <p className="py-6 text-center text-sm text-zinc-500">Sem vendas ainda — nada a apurar.</p>
              ) : (
                <div className="relative mt-3 overflow-x-auto">
                  <table className="w-full min-w-[640px] text-sm">
                    <thead className="text-left text-xs text-zinc-500">
                      <tr>
                        <th className="py-2 pr-3 font-medium">Mês</th>
                        <th className="py-2 pr-3 text-right font-medium">Vendas (ações)</th>
                        <th className="py-2 pr-3 text-right font-medium">Resultado</th>
                        <th className="py-2 pr-3 font-medium">Situação</th>
                        <th className="py-2 pr-3 text-right font-medium">Imposto</th>
                        <th className="py-2 text-right font-medium">DARF</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-100">
                      {data.tax_months.map((m) => {
                        const total = Number(m.result_acoes) + Number(m.result_comum) + Number(m.result_fii);
                        return (
                          <tr key={m.month}>
                            <td className="py-2 pr-3">{formatMonthShort(m.month)}</td>
                            <td className="py-2 pr-3 text-right">{formatBRL(m.sales_acoes)}</td>
                            <td className="py-2 pr-3 text-right">
                              <Signed value={total.toFixed(2)} />
                            </td>
                            <td className="py-2 pr-3 text-xs text-zinc-600">
                              {Number(m.exempt_profit) > 0 && `Lucro isento ${formatBRL(m.exempt_profit)}. `}
                              {Number(m.taxable) > 0 && `Tributável ${formatBRL(m.taxable)}. `}
                              {Number(m.carried) > 0 && `${formatBRL(m.carried)} acumulado (DARF < R$ 10). `}
                              {(Number(m.losses_comum) > 0 || Number(m.losses_fii) > 0) &&
                                `Prejuízo a compensar: ${formatBRL(Number(m.losses_comum) + Number(m.losses_fii))}.`}
                            </td>
                            <td className="py-2 pr-3 text-right">{formatBRL(m.tax)}</td>
                            <td className="py-2 text-right font-semibold">
                              {Number(m.darf) > 0 ? (
                                <>
                                  {formatBRL(m.darf)}
                                  {m.due_date && <span className="block text-xs font-normal text-zinc-500">até {formatShortDate(m.due_date)}</span>}
                                </>
                              ) : (
                                "—"
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
              <p className="mt-3 text-xs text-zinc-500">{data.disclaimer}</p>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
