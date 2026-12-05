"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { HelpLink } from "@/components/help/help-link";
import { openPluggyConnect } from "@/components/openfinance/pluggy-widget";
import { Alert, Button, Card, Field, PageHeader, SecondaryButton } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { formatShortDate } from "@/lib/format";
import {
  useAccounts,
  useAddOpenFinanceItem,
  useDisconnectOpenFinance,
  useLinkOpenFinanceAccount,
  useOpenFinance,
  useRemoveOpenFinanceItem,
  useSaveOpenFinanceCredentials,
  useSetSecretExpiry,
  useSyncOpenFinance,
} from "@/lib/queries";
import type { OpenFinance, OpenFinanceAccount } from "@/lib/types";

function message(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback;
}

function when(iso: string) {
  return new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

const ITEM_STATUS: Record<string, string> = {
  UPDATED: "Em dia",
  UPDATING: "Atualizando",
  OUTDATED: "Desatualizada",
  LOGIN_ERROR: "Precisa autorizar de novo",
  WAITING_USER_INPUT: "Esperando você",
};

function CredentialsForm({ onDone }: { onDone?: () => void }) {
  const save = useSaveOpenFinanceCredentials();
  const [clientId, setClientId] = useState("");
  const [secret, setSecret] = useState("");
  const [expires, setExpires] = useState("");

  function submit(e: FormEvent) {
    e.preventDefault();
    save.mutate({ client_id: clientId.trim(), client_secret: secret.trim(), secret_expires_on: expires || null }, {
      onSuccess: () => {
        setSecret("");
        setClientId("");
        onDone?.();
      },
    });
  }

  return (
    <form onSubmit={submit} className="mt-4 space-y-3" autoComplete="off">
      <Field id="of-client-id" label="Client ID" value={clientId} onChange={(e) => setClientId(e.target.value)}
             required spellCheck={false} autoComplete="off" />
      <Field id="of-secret" label="Client Secret" type="password" value={secret}
             onChange={(e) => setSecret(e.target.value)} required spellCheck={false} autoComplete="new-password"
             hint="Conferimos no Pluggy antes de guardar. Depois de salvo, ele não aparece mais em lugar nenhum." />
      <Field id="of-expires" label="Secret válido até (opcional)" type="date" value={expires}
             onChange={(e) => setExpires(e.target.value)}
             hint="Aparece embaixo do Client Secret no painel do Pluggy. Com ela, avisamos 15 dias antes de vencer." />
      {save.isError && <Alert>{message(save.error, "Não foi possível salvar.")}</Alert>}
      <Button type="submit" loading={save.isPending}>Salvar credencial</Button>
    </form>
  );
}

function HowTo() {
  return (
    <details className="mt-3 rounded-xl bg-zinc-50 p-3.5 text-sm text-zinc-700">
      <summary className="cursor-pointer font-medium text-zinc-800">Como pegar o Client ID e o Secret</summary>
      <ol className="mt-2 list-decimal space-y-1.5 pl-5">
        <li>
          Crie sua conta em <a className="text-brand-700 underline" href="https://meu.pluggy.ai" target="_blank"
                                rel="noreferrer">meu.pluggy.ai</a> e conecte seus bancos por lá (o banco pede a sua
          autorização; ela vale 1 ano).
        </li>
        <li>
          Entre no <a className="text-brand-700 underline" href="https://dashboard.pluggy.ai" target="_blank"
                      rel="noreferrer">painel do Pluggy</a> com a mesma conta e crie uma <strong>aplicação só para o
          Porquinho</strong>. Assim, para cortar o acesso basta gerar um Secret novo lá.
        </li>
        <li>Copie o Client ID e o Client Secret da aplicação (o Secret aparece uma vez só) e cole aqui.</li>
      </ol>
      <p className="mt-2 text-xs text-zinc-500">
        O acesso é só de leitura: o Open Finance do Meu Pluggy compartilha dados, não faz pagamentos.
      </p>
    </details>
  );
}

function AccountRow({ link }: { link: OpenFinanceAccount }) {
  const { data: accounts = [] } = useAccounts();
  const linkMutation = useLinkOpenFinanceAccount();
  const options = accounts.filter((a) => a.type === link.type);
  const suggested = options.find((a) => a.id === link.suggested_account_id);
  const value = link.ignored ? "__ignore" : link.account?.id ?? "";

  function change(v: string) {
    if (v === "__new") linkMutation.mutate({ id: link.id, create: true });
    else if (v === "__ignore") linkMutation.mutate({ id: link.id, ignored: true });
    else linkMutation.mutate({ id: link.id, account_id: v || null });
  }

  return (
    <li className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium text-zinc-900">{link.name}</p>
        <p className="text-xs text-zinc-500">
          {link.type === "credit_card" ? "Cartão" : "Conta"}
          {link.number_hint ? ` · final ${link.number_hint}` : ""}
          {link.synced_until ? ` · até ${formatShortDate(link.synced_until)}` : ""}
        </p>
        {linkMutation.isError && <p className="mt-1 text-xs text-red-600">{message(linkMutation.error, "Não deu certo.")}</p>}
      </div>
      <div className="flex shrink-0 items-center gap-2">
        {suggested && !link.account && !link.ignored && (
          <SecondaryButton onClick={() => change(suggested.id)} disabled={linkMutation.isPending}>
            Usar {suggested.name}
          </SecondaryButton>
        )}
        <label className="sr-only" htmlFor={`of-link-${link.id}`}>Conta do Porquinho para {link.name}</label>
        <select
          id={`of-link-${link.id}`}
          value={value}
          disabled={linkMutation.isPending}
          onChange={(e) => change(e.target.value)}
          className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm sm:w-56"
        >
          <option value="">Escolher a conta…</option>
          {options.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          <option value="__new">Criar conta nova</option>
          <option value="__ignore">Não importar</option>
        </select>
      </div>
    </li>
  );
}

/** Até quando o Client Secret vale; dá para corrigir com a data do painel do Pluggy. */
function SecretExpiry({ data }: { data: NonNullable<OpenFinance["connection"]> }) {
  const setExpiry = useSetSecretExpiry();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(data.secret_expires_on ?? "");
  if (!data.secret_expires_on && !editing) return null;
  return editing ? (
    <form
      className="mt-2 flex flex-wrap items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (value) setExpiry.mutate(value, { onSuccess: () => setEditing(false) });
      }}
    >
      <Field id="of-expiry-edit" label="Secret válido até (painel do Pluggy)" type="date" value={value}
             onChange={(e) => setValue(e.target.value)} required />
      <Button type="submit" loading={setExpiry.isPending}>Salvar</Button>
      <SecondaryButton type="button" onClick={() => setEditing(false)}>Cancelar</SecondaryButton>
    </form>
  ) : (
    <p className="mt-1 text-sm text-zinc-600">
      Secret válido até <strong>{formatShortDate(data.secret_expires_on!)}</strong>
      {data.secret_expiry_estimated ? " (estimado)" : ""}.{" "}
      <button type="button" className="font-medium text-brand-600" onClick={() => setEditing(true)}>
        {data.secret_expiry_estimated ? "Informar a data do painel" : "Corrigir"}
      </button>
    </p>
  );
}

function Connected({ data }: { data: NonNullable<OpenFinance["connection"]> }) {
  const [changing, setChanging] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [itemId, setItemId] = useState("");
  const [widgetError, setWidgetError] = useState<string | null>(null);
  const [opening, setOpening] = useState(false);
  const [pasteOpen, setPasteOpen] = useState(false);
  const disconnect = useDisconnectOpenFinance();
  const addItem = useAddOpenFinanceItem();
  const removeItem = useRemoveOpenFinanceItem();
  const sync = useSyncOpenFinance();
  const broken = data.status === "expired" || data.status === "invalid";
  const pending = data.accounts.filter((a) => !a.account && !a.ignored).length;

  async function connect(updateItem?: string) {
    setWidgetError(null);
    setOpening(true);
    try {
      const q = updateItem ? `?item_id=${encodeURIComponent(updateItem)}` : "";
      const { access_token } = await api<{ access_token: string }>(`/openfinance/connect-token${q}`, { method: "POST" });
      await openPluggyConnect({
        connectToken: access_token,
        updateItem,
        onSuccess: ({ item }) => addItem.mutate(item.id),
        onError: (err) => {
          // O Meu Pluggy já estava conectado nesta aplicação (ex.: pelo Demo do painel): reaproveita.
          const existing = err?.data?.item?.id;
          if (existing) {
            addItem.mutate(existing);
            return;
          }
          if ((err?.message ?? "").includes("ITEM_USER_ALREADY_EXISTS")) {
            setWidgetError(
              "Seu Meu Pluggy já está conectado nesta aplicação do Pluggy. Cole abaixo o Item ID que aparece no " +
                "painel do Pluggy (sua aplicação → Demo).",
            );
            setPasteOpen(true);
            return;
          }
          setWidgetError(err?.message || "A conexão não foi concluída.");
        },
      });
    } catch (err) {
      setWidgetError(message(err, "Não foi possível abrir a janela do Pluggy."));
    } finally {
      setOpening(false);
    }
  }

  return (
    <div className="grid gap-4">
      {(data.notices ?? []).map((n) => (
        <div key={n.key} role="alert"
          className={`rounded-2xl px-4 py-3 text-sm ${n.level === "expired" ? "bg-rose-50 text-rose-800" : "bg-amber-50 text-amber-900"}`}>
          {n.text}
        </div>
      ))}
      <Card>
        <h2 className="font-semibold text-zinc-900">1. Sua credencial do Pluggy</h2>
        <p className="mt-1 text-sm text-zinc-600">
          Client ID terminado em <strong className="font-mono">{data.client_id_hint}</strong>, guardado cifrado.
        </p>
        <SecretExpiry data={data} />
        {broken && <div className="mt-3"><Alert>{data.last_error}</Alert></div>}
        <div className="mt-3 flex flex-wrap gap-2">
          <SecondaryButton onClick={() => setChanging((v) => !v)}>{changing ? "Cancelar" : "Trocar credencial"}</SecondaryButton>
          {confirming ? (
            <>
              <Button className="bg-red-600 hover:bg-red-700" loading={disconnect.isPending}
                      onClick={() => disconnect.mutate()}>Sim, desconectar</Button>
              <SecondaryButton onClick={() => setConfirming(false)}>Não</SecondaryButton>
            </>
          ) : (
            <SecondaryButton onClick={() => setConfirming(true)}>Desconectar</SecondaryButton>
          )}
        </div>
        {confirming && (
          <p className="mt-2 text-xs text-zinc-500">
            Apaga a credencial e os vínculos daqui. Os lançamentos já importados continuam no Porquinho.
          </p>
        )}
        {(changing || broken) && <><CredentialsForm onDone={() => setChanging(false)} /><HowTo /></>}
      </Card>

      <Card>
        <h2 className="font-semibold text-zinc-900">2. Seus bancos</h2>
        <p className="mt-1 text-sm text-zinc-600">
          Na janela do Pluggy, escolha <strong>MeuPluggy</strong> e entre com a sua conta do Meu Pluggy.
        </p>
        {data.items.length > 0 && (
          <ul className="mt-3 divide-y divide-zinc-100">
            {data.items.map((item) => (
              <li key={item.item_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                <div>
                  <p className="font-medium text-zinc-900">{item.connector_name ?? "Conexão"}</p>
                  <p className="text-xs text-zinc-500">
                    {ITEM_STATUS[item.status ?? ""] ?? item.status ?? ""}
                    {item.consent_expires_at ? ` · autorização até ${formatShortDate(item.consent_expires_at.slice(0, 10))}` : ""}
                  </p>
                </div>
                <div className="flex gap-2">
                  {item.status === "LOGIN_ERROR" && (
                    <SecondaryButton onClick={() => connect(item.item_id)} disabled={opening}>Autorizar de novo</SecondaryButton>
                  )}
                  <SecondaryButton onClick={() => removeItem.mutate(item.item_id)} disabled={removeItem.isPending}>
                    Remover
                  </SecondaryButton>
                </div>
              </li>
            ))}
          </ul>
        )}
        <div className="mt-3">
          <Button onClick={() => connect()} loading={opening || addItem.isPending} disabled={broken}>
            {data.items.length ? "Conectar outro" : "Conectar o Meu Pluggy"}
          </Button>
        </div>
        {(widgetError || addItem.isError) && (
          <div className="mt-3"><Alert>{widgetError ?? message(addItem.error, "Não foi possível adicionar.")}</Alert></div>
        )}
        <details className="mt-3 text-sm text-zinc-600" open={pasteOpen}
                 onToggle={(e) => setPasteOpen(e.currentTarget.open)}>
          <summary className="cursor-pointer">Prefere colar o id da conexão?</summary>
          <form
            className="mt-2 flex flex-col gap-2 sm:flex-row sm:items-end"
            onSubmit={(e) => {
              e.preventDefault();
              addItem.mutate(itemId.trim(), { onSuccess: () => setItemId("") });
            }}
          >
            <div className="flex-1">
              <Field id="of-item" label="Item ID (painel do Pluggy → Demo)" value={itemId}
                     onChange={(e) => setItemId(e.target.value)} required spellCheck={false} />
            </div>
            <SecondaryButton type="submit" disabled={addItem.isPending}>Adicionar</SecondaryButton>
          </form>
        </details>
      </Card>

      {data.accounts.length > 0 && (
        <Card>
          <h2 className="font-semibold text-zinc-900">3. Onde entra cada conta</h2>
          <p className="mt-1 text-sm text-zinc-600">
            Se você já importava extratos dessa conta, escolha a mesma: o que já existe não é duplicado.
          </p>
          <ul className="mt-2 divide-y divide-zinc-100">
            {data.accounts.map((a) => <AccountRow key={a.id} link={a} />)}
          </ul>
        </Card>
      )}

      {data.items.length > 0 && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-semibold text-zinc-900">Sincronizar</h2>
              <p className="mt-1 text-sm text-zinc-600">
                {data.last_sync_at ? `Última vez: ${when(data.last_sync_at)}.` : "Ainda não sincronizado."}{" "}
                O Porquinho busca sozinho uma vez por dia, quando você abre o app.
              </p>
            </div>
            <Button onClick={() => sync.mutate(false)} loading={sync.isPending} disabled={broken || pending === data.accounts.length}>
              Sincronizar agora
            </Button>
          </div>
          {sync.isSuccess && (
            <p className="mt-3 rounded-xl bg-brand-50 px-3.5 py-2.5 text-sm text-brand-800" role="status">
              {sync.data.message}
              {sync.data.imported > 0 && (
                <> <Link href="/transacoes" className="font-medium underline">Ver no extrato</Link></>
              )}
            </p>
          )}
          {sync.isError && <div className="mt-3"><Alert>{message(sync.error, "Não foi possível sincronizar.")}</Alert></div>}
          <p className="mt-3 text-xs text-zinc-500">
            O Meu Pluggy atualiza os dados do banco 1 vez a cada 24 horas. Cada sincronização aparece no histórico de
            importações e pode ser desfeita.
          </p>
        </Card>
      )}
    </div>
  );
}

export default function OpenFinancePage() {
  const { data, isLoading } = useOpenFinance();

  return (
    <>
      <PageHeader title="Open Finance" subtitle="Seus bancos entram sozinhos no Porquinho, pelo Meu Pluggy." />
      <div className="-mt-3 mb-5 flex flex-wrap gap-x-4 gap-y-1">
        <Link href="/importar" className="text-sm text-zinc-500 hover:text-zinc-800">Voltar para importar extrato</Link>
        <HelpLink topic="open-finance" />
      </div>

      {isLoading || !data ? (
        <Card><p className="text-sm text-zinc-500">Carregando…</p></Card>
      ) : !data.available ? (
        <Card>
          <p className="text-sm text-zinc-700">O Open Finance ainda não está ativado neste servidor.</p>
        </Card>
      ) : data.connection ? (
        <Connected data={data.connection} />
      ) : (
        <Card className="max-w-xl">
          <h2 className="font-semibold text-zinc-900">1. Sua credencial do Pluggy</h2>
          <p className="mt-1 text-sm text-zinc-600">
            Cada pessoa usa a própria conta do Meu Pluggy (gratuita para uso pessoal). Sua credencial fica guardada
            cifrada, só serve para ler os seus dados e você pode apagar quando quiser.
          </p>
          <HowTo />
          <CredentialsForm />
        </Card>
      )}
    </>
  );
}
