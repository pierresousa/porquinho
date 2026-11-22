"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, SecondaryButton, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatBRL, formatPercent } from "@/lib/format";
import {
  useAddWallet,
  useCryptoChains,
  useCryptoPortfolio,
  useDeleteWallet,
  useSyncStale,
  useSyncWallet,
} from "@/lib/queries";
import type { CryptoAsset, CryptoWallet } from "@/lib/types";

function formatQty(value: string) {
  const n = Number(value);
  return n.toLocaleString("pt-BR", { maximumFractionDigits: n < 1 ? 8 : 4 });
}

function shortAddress(address: string) {
  return address.length > 16 ? `${address.slice(0, 8)}…${address.slice(-6)}` : address;
}

function Pnl({ value, pct }: { value: string | null; pct?: string | null }) {
  if (value === null) return <span className="text-zinc-400">—</span>;
  const n = Number(value);
  const up = n >= 0;
  return (
    <span className="font-medium text-zinc-900">
      <span aria-hidden="true" style={{ color: up ? "var(--status-good)" : "var(--status-critical)" }}>
        {up ? "▲" : "▼"}
      </span>{" "}
      <span className="sr-only">{up ? "lucro de" : "prejuízo de"}</span>
      {formatBRL(Math.abs(n))}
      {pct !== undefined && pct !== null && <span className="ml-1 text-xs text-zinc-500">({formatPercent(Math.abs(Number(pct)), 1)})</span>}
    </span>
  );
}

function AddWallet() {
  const chains = useCryptoChains();
  const add = useAddWallet();
  const [chain, setChain] = useState("bitcoin");
  const [address, setAddress] = useState("");
  const [label, setLabel] = useState("");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const selected = chains.data?.find((c) => c.key === chain);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMessage(null);
    if (!address.trim()) return;
    try {
      const result = await add.mutateAsync({ chain, address: address.trim(), label: label.trim() || null });
      setAddress("");
      setLabel("");
      setMessage(
        result.ok
          ? { ok: true, text: `Carteira adicionada: ${result.new_movements} movimentações lidas.` }
          : { ok: false, text: `Carteira salva, mas a leitura falhou: ${result.error}` },
      );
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
        <SelectField id="cw-chain" label="Rede" value={chain} onChange={(e) => setChain(e.target.value)}>
          {(chains.data ?? []).map((c) => (
            <option key={c.key} value={c.key} disabled={!c.available}>
              {c.name} ({c.native_symbol}){c.available ? "" : " — indisponível"}
            </option>
          ))}
        </SelectField>
        {selected?.note && <p className="-mt-1 text-xs text-amber-700">{selected.note}</p>}
        <Field
          id="cw-address"
          label="Endereço"
          placeholder={chain === "bitcoin" ? "bc1q…" : "0x…"}
          autoComplete="off"
          spellCheck={false}
          value={address}
          onChange={(e) => setAddress(e.target.value)}
        />
        <Field id="cw-label" label="Apelido (opcional)" placeholder="Ex.: Ledger" maxLength={60} value={label} onChange={(e) => setLabel(e.target.value)} />
        <Button type="submit" loading={add.isPending} disabled={!address.trim()} className="w-full sm:w-auto">
          {add.isPending ? "Lendo a blockchain…" : "Adicionar e ler histórico"}
        </Button>
      </form>
    </Card>
  );
}

function AssetsCard({ assets, otherTokens }: { assets: CryptoAsset[]; otherTokens: number }) {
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
                <td className="py-2.5 pr-3 font-semibold">{a.asset}</td>
                <td className="py-2.5 pr-3 text-right">{formatQty(a.quantity)}</td>
                <td className="py-2.5 pr-3 text-right">
                  {a.average_cost_brl ? formatBRL(a.average_cost_brl) : <span className="text-xs text-zinc-400">sem histórico</span>}
                </td>
                <td className="py-2.5 pr-3 text-right">{a.price_brl ? formatBRL(a.price_brl) : "—"}</td>
                <td className="py-2.5 pr-3 text-right font-medium">{a.value_brl ? formatBRL(a.value_brl) : "—"}</td>
                <td className="py-2.5 text-right">
                  <Pnl value={a.pnl_brl} pct={a.pnl_pct} />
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
    </Card>
  );
}

function WalletRow({ wallet }: { wallet: CryptoWallet }) {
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
          <p className="truncate text-sm font-semibold">
            {wallet.label ?? shortAddress(wallet.address)}{" "}
            <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-zinc-600">
              {wallet.chain_name}
            </span>
          </p>
          <a
            href={wallet.explorer_url}
            target="_blank"
            rel="noreferrer"
            className="block truncate font-mono text-xs text-zinc-500 hover:text-brand-700"
          >
            {shortAddress(wallet.address)} ↗
          </a>
        </div>
        <span className="text-sm font-semibold">{wallet.value_brl ? formatBRL(wallet.value_brl) : "—"}</span>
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

export function CryptoPanel() {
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
          <p className="flex items-center justify-between text-xs font-medium text-zinc-500">
            Total em cripto
            {syncStale.isPending && <span className="text-brand-700">Atualizando carteiras…</span>}
          </p>
          <p className="mt-1 text-3xl font-semibold tracking-tight">{formatBRL(data.value_brl)}</p>
          <p className="mt-1 text-sm text-zinc-600">
            Custo {formatBRL(data.cost_brl)} · resultado <Pnl value={data.pnl_brl} />
          </p>
          {!data.prices_available && (
            <p className="mt-2 text-xs text-amber-700">! Cotação atual indisponível no momento — tente de novo em instantes.</p>
          )}
        </Card>
      )}

      {data && <AssetsCard assets={data.assets} otherTokens={data.other_tokens} />}

      <AddWallet />

      <Card>
        <h2 className="text-base font-semibold">Carteiras</h2>
        {portfolio.isPending ? (
          <div className="mt-3 h-20 animate-pulse rounded-xl bg-zinc-100" />
        ) : data && data.wallets.length > 0 ? (
          <ul className="mt-1 divide-y divide-zinc-100">
            {data.wallets.map((w) => (
              <WalletRow key={w.id} wallet={w} />
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-sm text-zinc-500">Nenhuma carteira ainda. Adicione um endereço público ao lado.</p>
        )}
        <p className="mt-4 text-xs leading-relaxed text-zinc-500">
          Preço médio = custo médio ponderado em reais (cotação do dia × PTAX). Transferências entre carteiras
          cadastradas aqui não contam como compra/venda; pontes entre redes e corretoras contam. As carteiras são
          atualizadas quando você abre esta aba (se a última leitura tiver mais de 1 hora) ou ao tocar em Sincronizar.
        </p>
      </Card>
    </div>
  );
}
