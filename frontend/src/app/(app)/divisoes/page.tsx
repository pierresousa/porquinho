"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, PageHeader } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatBRL } from "@/lib/format";
import { useCreateSplit, useSplitJoinOptions, useSplits } from "@/lib/queries";
import { NetBadge } from "@/components/splits/net-badge";

export default function SplitsPage() {
  const router = useRouter();
  const { activeWorkspace, user } = useAuth();
  const splits = useSplits();
  const create = useCreateSplit();
  const isFamily = activeWorkspace?.type === "group";
  const options = useSplitJoinOptions(isFamily);
  const family = options.data?.find((o) => o.workspace_id === activeWorkspace?.id);

  const [name, setName] = useState("");
  const [unchecked, setUnchecked] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (!name.trim()) {
      setError("Dê um nome para a divisão (ex.: Viagem, Churrasco).");
      return;
    }
    const memberIds = isFamily && family
      ? family.members.filter((m) => m.user_id && !unchecked.has(m.user_id)).map((m) => m.user_id as string)
      : null;
    try {
      const split = await create.mutateAsync({ name: name.trim(), member_ids: memberIds });
      router.push(`/divisoes/${split.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível criar a divisão.");
    }
  }

  const list = splits.data ?? [];

  return (
    <>
      <PageHeader
        title="Divisões"
        subtitle="Cada um lança o que gastou e o Porquinho diz quem paga quem para dividir por igual."
      />
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <Card>
          <h2 className="text-base font-semibold">Suas divisões</h2>
          {splits.isLoading ? (
            <p className="mt-3 text-sm text-zinc-500">Carregando…</p>
          ) : list.length === 0 ? (
            <p className="mt-3 text-sm text-zinc-500">
              Nenhuma divisão ainda. Crie uma ao lado e mande o link de convite para os amigos.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-zinc-100">
              {list.map((s) => (
                <li key={s.id}>
                  <Link href={`/divisoes/${s.id}`} className="flex items-center gap-3 py-3 hover:bg-zinc-50">
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium text-zinc-900">
                        {s.name}
                        {s.status === "closed" && (
                          <span className="ml-2 rounded-full bg-zinc-100 px-2 py-0.5 text-xs text-zinc-500">encerrada</span>
                        )}
                      </p>
                      <p className="truncate text-xs text-zinc-500">
                        {s.people} {s.people === 1 ? "pessoa" : "pessoas"} · {formatBRL(s.total_spent)} gastos
                      </p>
                    </div>
                    {s.my_net !== null && <NetBadge net={s.my_net} />}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card>
          <h2 className="text-base font-semibold">Nova divisão</h2>
          <form onSubmit={onSubmit} className="mt-3 space-y-3">
            <Field id="split-name" label="Nome" placeholder="Viagem para a praia" value={name}
              onChange={(e) => setName(e.target.value)} maxLength={80} />
            {isFamily ? (
              <fieldset className="space-y-2">
                <legend className="text-sm font-medium text-zinc-700">Quem da família participa</legend>
                <p className="text-xs text-zinc-500">
                  A família conta como uma parte só para pagar e receber (você é o principal), mas cada pessoa
                  marcada entra na conta da divisão.
                </p>
                {(family?.members ?? []).map((m) => {
                  const me = m.user_id === user?.id;
                  const checked = me || !unchecked.has(m.user_id ?? "");
                  return (
                    <label key={m.user_id} className="flex items-center gap-2 text-sm text-zinc-700">
                      <input
                        type="checkbox"
                        className="h-4 w-4 accent-brand-600"
                        checked={checked}
                        disabled={me}
                        onChange={() =>
                          setUnchecked((prev) => {
                            const next = new Set(prev);
                            if (next.has(m.user_id ?? "")) next.delete(m.user_id ?? "");
                            else next.add(m.user_id ?? "");
                            return next;
                          })
                        }
                      />
                      {m.name}
                      {me && <span className="text-xs text-zinc-400">(principal)</span>}
                    </label>
                  );
                })}
              </fieldset>
            ) : (
              <p className="text-xs text-zinc-500">
                Depois de criar, copie o link de convite. Quem entrar participa só desta divisão, sem acesso às
                suas finanças.
              </p>
            )}
            {error && <Alert>{error}</Alert>}
            <Button type="submit" loading={create.isPending} className="w-full">
              Criar divisão
            </Button>
          </form>
        </Card>
      </div>
    </>
  );
}
