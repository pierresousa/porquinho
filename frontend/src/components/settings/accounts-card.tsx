"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { ACCOUNT_TYPE_LABEL, INSTITUTION_LABEL } from "@/lib/labels";
import { useAccounts, useArchiveAccount, useCreateAccount } from "@/lib/queries";
import type { AccountType, Institution } from "@/lib/types";

export function AccountsCard() {
  const accounts = useAccounts();
  const create = useCreateAccount();
  const archive = useArchiveAccount();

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
      await create.mutateAsync({ name: name.trim(), type, institution });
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
      <p className="mt-1 text-sm text-zinc-500">Contas correntes, cartões de crédito e dinheiro.</p>

      <ul className="mt-3 divide-y divide-zinc-100">
        {accounts.data?.map((a) => (
          <li key={a.id} className="flex items-center gap-3 py-2.5">
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">{a.name}</span>
              <span className="block text-xs text-zinc-500">
                {ACCOUNT_TYPE_LABEL[a.type]} · {INSTITUTION_LABEL[a.institution]}
              </span>
            </span>
            <button
              type="button"
              onClick={() => onArchive(a.id)}
              onBlur={() => setConfirmId(null)}
              className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                confirmId === a.id ? "bg-red-600 text-white" : "text-zinc-500 hover:bg-zinc-100"
              }`}
            >
              {confirmId === a.id ? "Confirmar" : "Arquivar"}
            </button>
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
        <Button type="submit" loading={create.isPending} className="w-full sm:w-auto">
          Adicionar conta
        </Button>
      </form>
    </Card>
  );
}
