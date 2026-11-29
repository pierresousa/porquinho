"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { LogoutIcon } from "@/components/icons";
import { Alert, Button, Card, Field, SecondaryButton } from "@/components/ui";
import { ApiError, api, downloadFile } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatShortDate } from "@/lib/format";
import type { AuthSession } from "@/lib/types";

function message(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback;
}

/** Perfil com correção do nome (LGPD: direito de correção). */
export function ProfileCard() {
  const { user, reload, logout } = useAuth();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(user?.name ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (!name.trim()) return setError("Informe seu nome.");
    setSaving(true);
    try {
      await api("/auth/me", { method: "PATCH", json: { name: name.trim() } });
      await reload();
      setEditing(false);
    } catch (err) {
      setError(message(err, "Não foi possível salvar."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Perfil</h2>
      {editing ? (
        <form onSubmit={onSubmit} className="mt-3 space-y-3">
          <Field id="profile-name" label="Nome" value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />
          {error && <Alert>{error}</Alert>}
          <div className="flex gap-2">
            <Button type="submit" loading={saving}>Salvar</Button>
            <SecondaryButton type="button" onClick={() => { setEditing(false); setName(user?.name ?? ""); }}>Cancelar</SecondaryButton>
          </div>
        </form>
      ) : (
        <dl className="mt-3 space-y-2 text-sm">
          <div>
            <dt className="text-zinc-500">Nome</dt>
            <dd className="flex items-center gap-3 font-medium">
              {user?.name}
              <button type="button" className="text-xs font-normal text-brand-600" onClick={() => setEditing(true)}>Corrigir</button>
            </dd>
          </div>
          <div>
            <dt className="text-zinc-500">E-mail</dt>
            <dd className="font-medium">{user?.email}</dd>
          </div>
        </dl>
      )}
      <NotifyToggle />
      <button
        type="button"
        onClick={logout}
        className="mt-5 inline-flex items-center gap-2 rounded-xl border border-zinc-200 px-3.5 py-2 text-sm font-medium text-zinc-700 transition hover:border-brand-300 hover:text-brand-700"
      >
        <LogoutIcon className="h-4 w-4" />
        Sair
      </button>
    </Card>
  );
}

function NotifyToggle() {
  const { user, reload } = useAuth();
  const [saving, setSaving] = useState(false);
  const on = user?.notify_email !== false;
  return (
    <label className="mt-4 flex items-start gap-3 rounded-xl bg-zinc-50 p-3 text-sm">
      <input
        type="checkbox"
        className="mt-0.5 h-4 w-4 accent-brand-600"
        checked={on}
        disabled={saving}
        onChange={async () => {
          setSaving(true);
          try {
            await api("/auth/me", { method: "PATCH", json: { notify_email: !on } });
            await reload();
          } finally {
            setSaving(false);
          }
        }}
      />
      <span>
        <span className="font-medium text-zinc-800">Lembretes por e-mail</span>
        <span className="block text-xs text-zinc-500">
          Avisa quando a fatura fecha ou o extrato do mês já pode ser importado. No máximo um e-mail por dia.
        </span>
      </span>
    </label>
  );
}

function deviceName(agent: string | null) {
  if (!agent) return "Aparelho desconhecido";
  const os = /iPhone|iPad/.test(agent) ? "iPhone/iPad" : /Android/.test(agent) ? "Android" : /Windows/.test(agent)
    ? "Windows" : /Mac OS/.test(agent) ? "Mac" : /Linux/.test(agent) ? "Linux" : "Outro sistema";
  const browser = /Edg\//.test(agent) ? "Edge" : /Chrome\//.test(agent) ? "Chrome" : /Firefox\//.test(agent)
    ? "Firefox" : /Safari\//.test(agent) ? "Safari" : "navegador";
  return `${browser} no ${os}`;
}

/** Aparelhos conectados, com opção de desconectar. */
export function SessionsCard() {
  const [sessions, setSessions] = useState<AuthSession[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setSessions(await api<AuthSession[]>("/auth/sessions"));
    } catch (err) {
      setError(message(err, "Não foi possível carregar os aparelhos."));
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function revoke(id: string) {
    setError(null);
    try {
      await api<void>(`/auth/sessions/${id}`, { method: "DELETE" });
      await load();
    } catch (err) {
      setError(message(err, "Não foi possível desconectar."));
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Aparelhos conectados</h2>
      <p className="mt-0.5 text-sm text-zinc-500">Onde sua conta está aberta agora. Desconecte o que você não reconhece.</p>
      {sessions === null && !error ? (
        <div className="mt-3 h-12 animate-pulse rounded-xl bg-zinc-100" />
      ) : (
        <ul className="mt-3 divide-y divide-zinc-100">
          {(sessions ?? []).map((s) => (
            <li key={s.id} className="flex items-center gap-3 py-2.5 text-sm">
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium text-zinc-900">
                  {deviceName(s.user_agent)}
                  {s.current && <span className="ml-2 text-xs font-normal text-emerald-700">este aparelho</span>}
                </p>
                <p className="text-xs text-zinc-500">
                  Entrou em {formatShortDate(s.started_at.slice(0, 10))}, último uso em {formatShortDate(s.last_used_at.slice(0, 10))}
                </p>
              </div>
              {!s.current && (
                <button type="button" className="shrink-0 text-xs text-zinc-500 hover:text-red-600" onClick={() => revoke(s.id)}>
                  Desconectar
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
    </Card>
  );
}

/** Privacidade: cópia dos dados, documentos e exclusão da conta. */
export function PrivacyCard() {
  const { user, logout } = useAuth();
  const [busy, setBusy] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [secret, setSecret] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [removing, setRemoving] = useState(false);
  const hasPassword = user?.has_password !== false;

  async function download() {
    setBusy(true);
    setError(null);
    try {
      await downloadFile("/auth/me/data.json", "porquinho-minha-conta.json");
    } catch (err) {
      setError(message(err, "Não foi possível gerar a cópia."));
    } finally {
      setBusy(false);
    }
  }

  async function onDelete(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setRemoving(true);
    try {
      await api<void>("/auth/delete-account", {
        method: "POST",
        json: hasPassword ? { password: secret } : { confirm_email: secret },
      });
      await logout();
      window.location.assign("/");
    } catch (err) {
      setError(message(err, "Não foi possível excluir a conta."));
      setRemoving(false);
    }
  }

  return (
    <Card className="lg:col-span-2">
      <h2 className="text-base font-semibold">Privacidade e seus dados</h2>
      <p className="mt-0.5 max-w-2xl text-sm text-zinc-500">
        Seus dados ficam no Neon, sob controle do responsável pelo Porquinho, e não são vendidos nem repassados. Veja
        os detalhes na <Link href="/privacidade" className="text-brand-700 underline underline-offset-2">política de privacidade</Link>{" "}
        e nos <Link href="/termos" className="text-brand-700 underline underline-offset-2">termos de uso</Link>.
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        <SecondaryButton onClick={download} disabled={busy}>{busy ? "Gerando…" : "Baixar dados da minha conta"}</SecondaryButton>
      </div>
      <p className="mt-1.5 text-xs text-zinc-500">
        Nome, e-mail, aceite dos termos, espaços, aparelhos e divisões. Os lançamentos e investimentos estão no backup
        do espaço, em &ldquo;Seus dados&rdquo;.
      </p>

      <div className="mt-6 rounded-xl border border-red-200 bg-red-50/60 p-4">
        <h3 className="text-sm font-semibold text-red-800">Excluir minha conta</h3>
        <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-red-900/80">
          <li>Apaga sua conta, seu espaço pessoal e os grupos em que só você participa, com todos os dados.</li>
          <li>Grupos com outras pessoas continuam para elas. Se você for o dono, a posse passa para outro membro.</li>
          <li>Nas divisões de despesas, seu nome passa a aparecer como &ldquo;Conta excluída&rdquo;.</li>
          <li>Não dá para desfazer. Se quiser, baixe seus dados antes.</li>
        </ul>
        {deleting ? (
          <form onSubmit={onDelete} className="mt-3 max-w-sm space-y-3">
            <Field
              id="delete-confirm"
              label={hasPassword ? "Sua senha" : `Digite seu e-mail (${user?.email})`}
              type={hasPassword ? "password" : "email"}
              autoComplete={hasPassword ? "current-password" : "off"}
              value={secret}
              onChange={(e) => setSecret(e.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="submit"
                disabled={!secret || removing}
                className="rounded-xl bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
              >
                {removing ? "Excluindo…" : "Excluir conta definitivamente"}
              </button>
              <SecondaryButton type="button" onClick={() => { setDeleting(false); setSecret(""); }}>Cancelar</SecondaryButton>
            </div>
          </form>
        ) : (
          <button type="button" onClick={() => setDeleting(true)} className="mt-3 text-sm font-medium text-red-700 underline underline-offset-2">
            Quero excluir minha conta
          </button>
        )}
      </div>
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
    </Card>
  );
}

/** Aviso quando os termos/política mudaram desde o último aceite. */
export function TermsBanner() {
  const { user, reload } = useAuth();
  const [saving, setSaving] = useState(false);
  if (!user?.needs_terms) return null;
  return (
    <div role="status" className="mb-5 flex flex-wrap items-center gap-3 rounded-2xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-zinc-800">
      <p className="min-w-0 flex-1">
        Publicamos os <Link href="/termos" className="font-medium text-brand-700 underline underline-offset-2">termos de uso</Link> e a{" "}
        <Link href="/privacidade" className="font-medium text-brand-700 underline underline-offset-2">política de privacidade</Link>{" "}
        do Porquinho. Eles explicam onde seus dados ficam e quem tem acesso.
      </p>
      <Button
        loading={saving}
        onClick={async () => {
          setSaving(true);
          try {
            await api<void>("/auth/accept-terms", { method: "POST" });
            await reload();
          } finally {
            setSaving(false);
          }
        }}
      >
        Li e concordo
      </Button>
    </div>
  );
}
