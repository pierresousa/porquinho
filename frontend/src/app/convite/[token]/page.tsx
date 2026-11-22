"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { PiggyLogo } from "@/components/icons";
import { Splash } from "@/components/splash";
import { Alert, Button } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { withNext } from "@/lib/next-url";
import type { InvitePublic, Workspace } from "@/lib/types";

const STATUS_TEXT = {
  expired: "Este convite expirou. Peça um novo link para quem te convidou.",
  used: "Este convite já foi usado. Cada link vale para uma pessoa.",
  revoked: "Este convite foi cancelado.",
} as const;

export default function InvitePage() {
  const { token } = useParams<{ token: string }>();
  const router = useRouter();
  const { status, user, reload, setActiveWorkspace } = useAuth();
  const [invite, setInvite] = useState<InvitePublic | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [accepting, setAccepting] = useState(false);

  useEffect(() => {
    api<InvitePublic>(`/invites/${encodeURIComponent(token)}`, { auth: false })
      .then(setInvite)
      .catch((err) =>
        setLoadError(err instanceof ApiError && err.status === 404 ? "Convite não encontrado." : "Não foi possível abrir o convite."),
      );
  }, [token]);

  async function onAccept() {
    setAccepting(true);
    setError(null);
    try {
      const workspace = await api<Workspace>(`/invites/${encodeURIComponent(token)}/accept`, { method: "POST" });
      await reload();
      setActiveWorkspace(workspace.id);
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível aceitar o convite.");
      setAccepting(false);
    }
  }

  if (status === "loading" || (!invite && !loadError)) return <Splash />;

  const here = `/convite/${token}`;

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center bg-gradient-to-b from-brand-50 to-zinc-50 px-4 py-10">
      <div className="w-full max-w-sm rounded-2xl border border-zinc-200 bg-white p-6 text-center shadow-sm">
        <PiggyLogo className="mx-auto h-12 w-12" />
        {loadError || !invite ? (
          <p className="mt-4 text-sm text-zinc-600">{loadError}</p>
        ) : invite.status !== "valid" ? (
          <>
            <h1 className="mt-4 text-lg font-semibold">{invite.workspace_name}</h1>
            <p className="mt-2 text-sm text-zinc-600">{STATUS_TEXT[invite.status]}</p>
          </>
        ) : (
          <>
            <p className="mt-4 text-sm text-zinc-500">
              {invite.invited_by ? `${invite.invited_by} convidou você para` : "Você foi convidado para"}
            </p>
            <h1 className="mt-1 text-xl font-semibold">{invite.workspace_name}</h1>
            <p className="mt-2 text-xs text-zinc-500">
              No grupo, todos veem e lançam as finanças compartilhadas. Seu espaço pessoal continua só seu.
            </p>
            {invite.restricted_to_email && (
              <p className="mt-2 text-xs text-zinc-500">Este convite é para um e-mail específico.</p>
            )}

            {error && (
              <div className="mt-4 text-left">
                <Alert>{error}</Alert>
              </div>
            )}

            {status === "authenticated" ? (
              <div className="mt-5 space-y-2">
                <Button onClick={onAccept} loading={accepting} className="w-full">
                  Entrar no grupo
                </Button>
                <p className="text-xs text-zinc-400">Conectado como {user?.email}</p>
              </div>
            ) : (
              <div className="mt-5 flex flex-col gap-2">
                <Link
                  href={withNext("/cadastro", here)}
                  className="rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
                >
                  Criar conta e aceitar
                </Link>
                <Link
                  href={withNext("/login", here)}
                  className="rounded-xl border border-zinc-200 px-4 py-2.5 text-sm font-medium text-zinc-700 hover:border-brand-300"
                >
                  Já tenho conta
                </Link>
              </div>
            )}
          </>
        )}
        <Link href="/dashboard" className="mt-6 inline-block text-xs text-zinc-400 hover:text-zinc-600">
          Ir para o Porquinho
        </Link>
      </div>
    </main>
  );
}
