"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, SecondaryButton } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import {
  deleteGroup,
  inviteLink,
  renameGroup,
  useChangeRole,
  useCreateInvite,
  useInvites,
  useMembers,
  useRemoveMember,
  useRevokeInvite,
} from "@/lib/queries";

const ROLE_LABEL = { owner: "Dono", admin: "Admin", member: "Membro" } as const;

function errorText(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback;
}

function InviteBox({ canInviteAdmin }: { canInviteAdmin: boolean }) {
  const createInvite = useCreateInvite();
  const invites = useInvites(true);
  const revoke = useRevokeInvite();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"member" | "admin">("member");
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onGenerate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setCopied(false);
    try {
      const invite = await createInvite.mutateAsync({ email: email.trim() || null, role });
      setLink(inviteLink(invite.token));
      setEmail("");
    } catch (err) {
      setError(errorText(err, "Não foi possível gerar o convite."));
    }
  }

  async function onCopy() {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  async function onShare() {
    if (!link) return;
    try {
      await navigator.share({ title: "Convite para o Porquinho", text: "Entre no nosso grupo no Porquinho:", url: link });
    } catch {
      /* usuário cancelou */
    }
  }

  const canShare = typeof navigator !== "undefined" && typeof navigator.share === "function";

  return (
    <div className="mt-5 rounded-xl bg-zinc-50 p-3.5">
      <h3 className="text-sm font-medium">Convidar</h3>
      <p className="mt-0.5 text-xs text-zinc-500">
        Gere um link e envie pelo WhatsApp ou e-mail. Cada link vale para uma pessoa, por 7 dias.
      </p>
      <form onSubmit={onGenerate} className="mt-3 flex flex-col gap-2 sm:flex-row" noValidate>
        <label htmlFor="invite-email" className="sr-only">
          E-mail (opcional)
        </label>
        <input
          id="invite-email"
          type="email"
          inputMode="email"
          placeholder="E-mail (opcional — restringe o convite)"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="min-w-0 flex-1 rounded-xl border border-zinc-300 bg-white px-3 py-2 text-base outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 sm:text-sm"
        />
        {canInviteAdmin && (
          <select
            aria-label="Papel"
            value={role}
            onChange={(e) => setRole(e.target.value as "member" | "admin")}
            className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
          >
            <option value="member">Membro</option>
            <option value="admin">Admin</option>
          </select>
        )}
        <Button type="submit" loading={createInvite.isPending}>
          Gerar link
        </Button>
      </form>
      {error && (
        <div className="mt-2">
          <Alert>{error}</Alert>
        </div>
      )}
      {link && (
        <div className="mt-3 space-y-2">
          <input
            readOnly
            value={link}
            onFocus={(e) => e.currentTarget.select()}
            aria-label="Link do convite"
            className="w-full rounded-xl border border-brand-200 bg-white px-3 py-2 font-mono text-xs text-zinc-700"
          />
          <div className="flex gap-2">
            <SecondaryButton type="button" onClick={onCopy}>
              {copied ? "✓ Copiado" : "Copiar link"}
            </SecondaryButton>
            {canShare && (
              <SecondaryButton type="button" onClick={onShare}>
                Compartilhar
              </SecondaryButton>
            )}
          </div>
        </div>
      )}

      {invites.data && invites.data.length > 0 && (
        <>
          <h4 className="mt-4 text-xs font-medium uppercase tracking-wide text-zinc-500">Convites pendentes</h4>
          <ul className="mt-1 divide-y divide-zinc-200">
            {invites.data.map((i) => (
              <li key={i.id} className="flex items-center gap-2 py-2 text-sm">
                <span className="min-w-0 flex-1 truncate">
                  {i.email ?? "Link aberto"} · {ROLE_LABEL[i.role]}
                  <span className="block text-xs text-zinc-500">
                    expira em {new Date(i.expires_at).toLocaleDateString("pt-BR")}
                  </span>
                </span>
                <button
                  type="button"
                  onClick={() => revoke.mutate(i.id)}
                  className="rounded-lg px-2 py-1 text-xs font-medium text-zinc-500 hover:bg-zinc-200"
                >
                  Cancelar
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

/** Gestão do grupo ativo: nome, membros, convites, sair/excluir. */
export function GroupManageCard() {
  const { activeWorkspace, reload } = useAuth();
  const isGroup = activeWorkspace?.type === "group";
  const role = activeWorkspace?.role;
  const isOwner = role === "owner";
  const isAdmin = role === "owner" || role === "admin";

  const members = useMembers(isGroup);
  const changeRole = useChangeRole();
  const removeMember = useRemoveMember();
  const [name, setName] = useState(activeWorkspace?.name ?? "");
  const [confirmName, setConfirmName] = useState("");
  const [confirmRemove, setConfirmRemove] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!isGroup || !activeWorkspace) return null;

  async function run(action: () => Promise<unknown>, fallback: string) {
    setError(null);
    setBusy(true);
    try {
      await action();
    } catch (err) {
      setError(errorText(err, fallback));
    } finally {
      setBusy(false);
    }
  }

  const me = members.data?.find((m) => m.is_me);

  return (
    <Card className="lg:col-span-2">
      <h2 className="text-base font-semibold">Grupo: {activeWorkspace.name}</h2>
      {error && (
        <div className="mt-3">
          <Alert>{error}</Alert>
        </div>
      )}

      {isAdmin && (
        <form
          className="mt-3 flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(async () => {
              await renameGroup(name.trim());
              await reload();
            }, "Não foi possível renomear.");
          }}
        >
          <label htmlFor="rename-group" className="sr-only">
            Nome do grupo
          </label>
          <input
            id="rename-group"
            value={name}
            maxLength={120}
            onChange={(e) => setName(e.target.value)}
            className="min-w-0 flex-1 rounded-xl border border-zinc-300 px-3 py-2 text-base sm:text-sm"
          />
          <SecondaryButton type="submit" disabled={busy || !name.trim() || name.trim() === activeWorkspace.name}>
            Renomear
          </SecondaryButton>
        </form>
      )}

      <h3 className="mt-5 text-sm font-medium">Membros</h3>
      <ul className="mt-1 divide-y divide-zinc-100">
        {members.data?.map((m) => {
          const canRemove = !m.is_me && m.role !== "owner" && (isOwner || (role === "admin" && m.role === "member"));
          return (
            <li key={m.user_id} className="flex flex-wrap items-center gap-2 py-2.5">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium">
                  {m.name}
                  {m.is_me ? " (você)" : ""}
                </span>
                <span className="block truncate text-xs text-zinc-500">{m.email}</span>
              </span>
              {isOwner && m.role !== "owner" ? (
                <select
                  aria-label={`Papel de ${m.name}`}
                  value={m.role}
                  onChange={(e) =>
                    run(
                      () => changeRole.mutateAsync({ userId: m.user_id, role: e.target.value as "admin" | "member" }),
                      "Não foi possível mudar o papel.",
                    )
                  }
                  className="rounded-lg border border-zinc-200 bg-white px-2 py-1 text-xs"
                >
                  <option value="member">Membro</option>
                  <option value="admin">Admin</option>
                </select>
              ) : (
                <span className="text-xs text-zinc-500">{ROLE_LABEL[m.role]}</span>
              )}
              {canRemove && (
                <button
                  type="button"
                  onClick={() => {
                    if (confirmRemove !== m.user_id) {
                      setConfirmRemove(m.user_id);
                      return;
                    }
                    setConfirmRemove(null);
                    run(() => removeMember.mutateAsync(m.user_id), "Não foi possível remover.");
                  }}
                  className={`rounded-lg px-2 py-1 text-xs font-medium ${
                    confirmRemove === m.user_id ? "bg-red-600 text-white" : "text-zinc-500 hover:bg-zinc-100"
                  }`}
                >
                  {confirmRemove === m.user_id ? "Confirmar" : "Remover"}
                </button>
              )}
            </li>
          );
        })}
      </ul>

      {isAdmin && <InviteBox canInviteAdmin={isOwner} />}

      <div className="mt-6 border-t border-zinc-100 pt-4">
        {isOwner ? (
          <div className="space-y-2">
            <h3 className="text-sm font-medium text-red-700">Excluir grupo</h3>
            <p className="text-xs text-zinc-500">
              Apaga para todos as contas, lançamentos, categorias e regras do grupo. Não dá para desfazer. Digite{" "}
              <strong>{activeWorkspace.name}</strong> para confirmar.
            </p>
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                aria-label="Confirme o nome do grupo"
                value={confirmName}
                onChange={(e) => setConfirmName(e.target.value)}
                className="min-w-0 flex-1 rounded-xl border border-zinc-300 px-3 py-2 text-base sm:text-sm"
              />
              <button
                type="button"
                disabled={busy || confirmName !== activeWorkspace.name}
                onClick={() =>
                  run(async () => {
                    await deleteGroup(confirmName);
                    await reload();
                  }, "Não foi possível excluir o grupo.")
                }
                className="rounded-xl bg-red-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40"
              >
                Excluir grupo
              </button>
            </div>
          </div>
        ) : (
          me && (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                run(async () => {
                  await removeMember.mutateAsync(me.user_id);
                  await reload();
                }, "Não foi possível sair do grupo.")
              }
              className="text-sm font-medium text-red-600 hover:text-red-700"
            >
              Sair do grupo
            </button>
          )
        )}
      </div>
    </Card>
  );
}
