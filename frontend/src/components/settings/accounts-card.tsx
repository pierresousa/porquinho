"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { ACCOUNT_TYPE_LABEL, INSTITUTION_LABEL } from "@/lib/labels";
import { useAuth } from "@/lib/auth-context";
import { AccountBalance } from "@/components/settings/account-balance";
import {
  useAccountBalances,
  useAccounts,
  useArchiveAccount,
  useCreateAccount,
  useMembers,
  useSetAccountOwner,
  useSetAccountShares,
} from "@/lib/queries";
import type { Account, AccountType, Institution } from "@/lib/types";

/** "Mostrar também em": grupos onde a conta aparece além do espaço dela (só o titular escolhe). */
function ShareChooser({ account }: { account: Account }) {
  const { workspaces, activeWorkspace } = useAuth();
  const share = useSetAccountShares();
  const groups = workspaces.filter((w) => w.type === "group" && w.id !== activeWorkspace?.id);
  if (!groups.length) return null;
  const current = new Set((account.shared_in ?? []).map((w) => w.id));

  function toggle(id: string, on: boolean) {
    const next = new Set(current);
    if (on) next.add(id);
    else next.delete(id);
    share.mutate({ id: account.id, workspace_ids: [...next] });
  }

  return (
    <details className="mt-1 text-xs text-zinc-500">
      <summary className="cursor-pointer select-none">
        {current.size ? `Aparece também em ${(account.shared_in ?? []).map((w) => w.name).join(", ")}` : "Mostrar também em um grupo"}
      </summary>
      <div className="mt-1.5 space-y-1">
        {groups.map((g) => (
          <label key={g.id} className="flex items-center gap-1.5 text-zinc-700">
            <input
              type="checkbox"
              checked={current.has(g.id)}
              disabled={share.isPending}
              onChange={(e) => toggle(g.id, e.target.checked)}
            />
            {g.name}
          </label>
        ))}
        <p className="text-zinc-400">Quem está no grupo vê e pode editar os lançamentos desta conta.</p>
        {share.isError && <p className="text-red-600">{share.error instanceof ApiError ? share.error.message : "Não deu certo."}</p>}
      </div>
    </details>
  );
}

export function AccountsCard() {
  const accounts = useAccounts();
  const create = useCreateAccount();
  const archive = useArchiveAccount();
  const setOwner = useSetAccountOwner();
  const balances = useAccountBalances();
  const { activeWorkspace, user } = useAuth();
  const isGroup = activeWorkspace?.type === "group";
  const members = useMembers(isGroup);
  const [ownerId, setOwnerId] = useState("");

  const [name, setName] = useState("");
  const [type, setType] = useState<AccountType>("checking");
  const [institution, setInstitution] = useState<Institution>("nubank");
  const [error, setError] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (!name.trim()) {
      setError("Dê um nome para a conta.");
      return;
    }
    try {
      await create.mutateAsync({ name: name.trim(), type, institution, owner_id: isGroup && ownerId ? ownerId : null });
      setName("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível criar a conta.");
    }
  }

  async function onArchive(id: string) {
    if (confirmId !== id) {
      setConfirmId(id);
      return;
    }
    try {
      await archive.mutateAsync(id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível arquivar a conta.");
    }
    setConfirmId(null);
  }

  return (
    <Card>
      <h2 id="contas" className="scroll-mt-24 text-base font-semibold">
        Contas
      </h2>
      <p className="mt-1 text-sm text-zinc-500">
        Contas correntes, cartões de crédito e dinheiro.
        {isGroup && " O titular é quem recebe os ganhos e gastos da conta, não importa quem importou o extrato."}
      </p>

      <ul className="mt-3 divide-y divide-zinc-100">
        {accounts.data?.map((a) => (
          <li key={a.id} className="flex items-start gap-3 py-2.5">
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">{a.name}</span>
              <span className="block text-xs text-zinc-500">
                {ACCOUNT_TYPE_LABEL[a.type]} · {INSTITUTION_LABEL[a.institution]}
              </span>
              {(a.type === "checking" || a.type === "cash") && (
                <AccountBalance accountId={a.id} view={balances.data?.find((b) => b.account_id === a.id)} />
              )}
              {a.home && (
                <span className="mt-1 block text-xs text-zinc-500">
                  {isGroup ? (
                    <>Compartilhada por {a.owner?.name ?? "o titular"}{a.home.name === "Pessoal" ? "" : ` (do grupo ${a.home.name})`}. Só o titular muda os dados da conta.</>
                  ) : (
                    <>Do grupo <strong className="font-medium text-zinc-700">{a.home.name}</strong>: aparece aqui porque você é o titular.</>
                  )}
                </span>
              )}
              {!a.home && (!isGroup || a.owner?.id === user?.id) && <ShareChooser account={a} />}
              {isGroup && !a.home && (
                <label className="mt-1 flex items-center gap-1.5 text-xs text-zinc-500">
                  Titular
                  <select
                    aria-label={`Titular de ${a.name}`}
                    value={a.owner?.id ?? ""}
                    onChange={(e) => e.target.value && setOwner.mutate({ id: a.id, owner_id: e.target.value })}
                    className="rounded-md border border-zinc-200 bg-white px-1.5 py-0.5 text-xs text-zinc-700"
                  >
                    {!a.owner && <option value="">—</option>}
                    {(members.data ?? []).map((m) => (
                      <option key={m.user_id} value={m.user_id}>{m.name}</option>
                    ))}
                  </select>
                </label>
              )}
            </span>
            {!a.home && <button
              type="button"
              onClick={() => onArchive(a.id)}
              onBlur={() => setConfirmId(null)}
              className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                confirmId === a.id ? "bg-red-600 text-white" : "text-zinc-500 hover:bg-zinc-100"
              }`}
            >
              {confirmId === a.id ? "Confirmar" : "Arquivar"}
            </button>}
          </li>
        ))}
        {accounts.isSuccess && accounts.data.length === 0 && (
          <li className="py-2.5 text-sm text-zinc-500">Nenhuma conta ainda.</li>
        )}
      </ul>

      <form onSubmit={onSubmit} className="mt-4 space-y-3 rounded-xl bg-zinc-50 p-3.5" noValidate>
        <p className="text-sm font-medium">Nova conta</p>
        {error && <Alert>{error}</Alert>}
        <Field
          id="account-name"
          label="Nome"
          placeholder="Ex.: Nubank, Cartão Itaú"
          maxLength={80}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <div className="grid grid-cols-2 gap-3">
          <SelectField
            id="account-type"
            label="Tipo"
            value={type}
            onChange={(e) => setType(e.target.value as AccountType)}
          >
            {(Object.keys(ACCOUNT_TYPE_LABEL) as AccountType[]).map((t) => (
              <option key={t} value={t}>
                {ACCOUNT_TYPE_LABEL[t]}
              </option>
            ))}
          </SelectField>
          <SelectField
            id="account-institution"
            label="Banco"
            value={institution}
            onChange={(e) => setInstitution(e.target.value as Institution)}
          >
            {(Object.keys(INSTITUTION_LABEL) as Institution[]).map((i) => (
              <option key={i} value={i}>
                {INSTITUTION_LABEL[i]}
              </option>
            ))}
          </SelectField>
        </div>
        {isGroup && (
          <SelectField id="account-owner" label="Titular (de quem é a conta)" value={ownerId || user?.id || ""}
            onChange={(e) => setOwnerId(e.target.value)}>
            {(members.data ?? []).map((m) => (
              <option key={m.user_id} value={m.user_id}>{m.name}</option>
            ))}
          </SelectField>
        )}
        <Button type="submit" loading={create.isPending} className="w-full sm:w-auto">
          Adicionar conta
        </Button>
      </form>
    </Card>
  );
}
