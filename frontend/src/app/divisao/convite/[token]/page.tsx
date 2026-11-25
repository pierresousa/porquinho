"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { PiggyLogo } from "@/components/icons";
import { CompanionsInput } from "@/components/splits/companions-input";
import { Splash } from "@/components/splash";
import { Alert, Button, Segmented } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { withNext } from "@/lib/next-url";
import { useSplitJoinOptions } from "@/lib/queries";
import type { SplitDetail } from "@/lib/types";

interface SplitInvitePublic {
  split_name: string;
  invited_by: string | null;
  people: number;
  status: "valid" | "expired" | "revoked" | "closed";
}

const STATUS_TEXT = {
  expired: "Este convite expirou. Peça um novo link para quem te convidou.",
  revoked: "Este convite foi cancelado.",
  closed: "Esta divisão já foi encerrada.",
} as const;

export default function SplitInvitePage() {
  const { token } = useParams<{ token: string }>();
  const router = useRouter();
  const { status, user } = useAuth();
  const [invite, setInvite] = useState<SplitInvitePublic | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [accepting, setAccepting] = useState(false);
  const [mode, setMode] = useState<"solo" | "family">("solo");
  const [familyId, setFamilyId] = useState("");
  const [excluded, setExcluded] = useState<Set<string>>(new Set());
  const [companions, setCompanions] = useState<string[]>([]);
  const options = useSplitJoinOptions(status === "authenticated");
  const families = options.data ?? [];
  const family = families.find((f) => f.workspace_id === familyId) ?? families[0];

  useEffect(() => {
    api<SplitInvitePublic>(`/split-invites/${encodeURIComponent(token)}`, { auth: false })
      .then(setInvite)
      .catch((err) =>
        setLoadError(err instanceof ApiError && err.status === 404 ? "Convite não encontrado." : "Não foi possível abrir o convite."),
      );
  }, [token]);

  async function onAccept() {
    setAccepting(true);
    setError(null);
    const body =
      mode === "family" && family
        ? {
            workspace_id: family.workspace_id,
            member_ids: family.members.filter((m) => m.user_id && !excluded.has(m.user_id)).map((m) => m.user_id),
            companions,
          }
        : { companions };
    try {
      const split = await api<SplitDetail>(`/split-invites/${encodeURIComponent(token)}/accept`, { method: "POST", json: body });
      router.replace(`/divisoes/${split.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível entrar na divisão.");
      setAccepting(false);
    }
  }

  if (status === "loading" || (!invite && !loadError)) return <Splash />;
  const here = `/divisao/convite/${token}`;

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center bg-gradient-to-b from-brand-50 to-zinc-50 px-4 py-10">
      <div className="w-full max-w-sm rounded-2xl border border-zinc-200 bg-white p-6 text-center shadow-sm">
        <PiggyLogo className="mx-auto h-12 w-12" />
        {loadError || !invite ? (
          <p className="mt-4 text-sm text-zinc-600">{loadError}</p>
        ) : invite.status !== "valid" ? (
          <>
            <h1 className="mt-4 text-lg font-semibold">{invite.split_name}</h1>
            <p className="mt-2 text-sm text-zinc-600">{STATUS_TEXT[invite.status]}</p>
          </>
        ) : (
          <>
            <p className="mt-4 text-sm text-zinc-500">
              {invite.invited_by ? `${invite.invited_by} chamou você para dividir as despesas de` : "Você foi chamado para dividir as despesas de"}
            </p>
            <h1 className="mt-1 text-xl font-semibold">{invite.split_name}</h1>
            <p className="mt-2 text-xs text-zinc-500">
              {invite.people} {invite.people === 1 ? "pessoa" : "pessoas"} até agora. Você entra só nesta divisão:
              ninguém vê suas finanças e você não entra no espaço de ninguém.
            </p>

            {status === "authenticated" && families.length > 0 && (
              <div className="mt-5 space-y-3 text-left">
                <Segmented
                  label="Como participar"
                  value={mode}
                  onChange={setMode}
                  options={[
                    { value: "solo", label: "Só eu" },
                    { value: "family", label: "Com a família" },
                  ]}
                />
                {mode === "family" && family && (
                  <div className="space-y-2 rounded-xl bg-zinc-50 p-3">
                    {families.length > 1 && (
                      <select
                        aria-label="Grupo da família"
                        value={family.workspace_id}
                        onChange={(e) => { setFamilyId(e.target.value); setExcluded(new Set()); }}
                        className="w-full rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-sm"
                      >
                        {families.map((f) => <option key={f.workspace_id} value={f.workspace_id}>{f.name}</option>)}
                      </select>
                    )}
                    <p className="text-xs text-zinc-500">
                      A família paga e recebe por você, mas cada pessoa marcada conta na divisão.
                    </p>
                    {family.members.map((m) => {
                      const me = m.user_id === user?.id;
                      return (
                        <label key={m.user_id} className="flex items-center gap-2 text-sm">
                          <input type="checkbox" className="h-4 w-4 accent-brand-600" disabled={me}
                            checked={me || !excluded.has(m.user_id ?? "")}
                            onChange={() => setExcluded((prev) => {
                              const next = new Set(prev);
                              const key = m.user_id ?? "";
                              if (next.has(key)) next.delete(key); else next.add(key);
                              return next;
                            })} />
                          {m.name}
                        </label>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            {status === "authenticated" && (
              <div className="mt-4">
                <CompanionsInput value={companions} onChange={setCompanions} />
              </div>
            )}

            {error && <div className="mt-4 text-left"><Alert>{error}</Alert></div>}

            {status === "authenticated" ? (
              <div className="mt-5 space-y-2">
                <Button onClick={onAccept} loading={accepting} className="w-full">Entrar na divisão</Button>
                <p className="text-xs text-zinc-400">Conectado como {user?.email}</p>
              </div>
            ) : (
              <div className="mt-5 flex flex-col gap-2">
                <Link href={withNext("/cadastro", here)}
                  className="rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700">
                  Criar conta e entrar
                </Link>
                <Link href={withNext("/login", here)}
                  className="rounded-xl border border-zinc-200 px-4 py-2.5 text-sm font-medium text-zinc-700 hover:border-brand-300">
                  Já tenho conta
                </Link>
              </div>
            )}
          </>
        )}
        <Link href="/divisoes" className="mt-6 inline-block text-xs text-zinc-400 hover:text-zinc-600">
          Ir para o Porquinho
        </Link>
      </div>
    </main>
  );
}
