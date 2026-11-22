"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, SecondaryButton } from "@/components/ui";
import { ApiError, api, downloadFile, setAccessToken } from "@/lib/api";
import { useAuth, workspaceLabel } from "@/lib/auth-context";
import type { TokenResponse } from "@/lib/types";

export function PasswordCard() {
  const { user, reload } = useAuth();
  const hasPassword = user?.has_password !== false;
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMessage(null);
    if (next.length < 8) {
      setMessage({ ok: false, text: "A nova senha precisa ter pelo menos 8 caracteres." });
      return;
    }
    setLoading(true);
    try {
      const tokens = await api<TokenResponse>("/auth/change-password", {
        method: "POST",
        json: { current_password: hasPassword ? current : null, new_password: next },
      });
      setAccessToken(tokens.access_token);
      if (!hasPassword) await reload();
      setCurrent("");
      setNext("");
      setMessage({
        ok: true,
        text: hasPassword
          ? "Senha alterada. As sessões em outros aparelhos foram encerradas."
          : "Senha criada. Agora você também pode entrar com e-mail e senha.",
      });
    } catch (err) {
      setMessage({ ok: false, text: err instanceof ApiError ? err.message : "Não foi possível alterar a senha." });
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Senha</h2>
      {!hasPassword && (
        <p className="mt-1 text-sm text-zinc-500">Você entra com o Google. Se quiser, crie uma senha para entrar também por e-mail.</p>
      )}
      <form onSubmit={onSubmit} className="mt-3 space-y-3" noValidate>
        {message && (message.ok ? <p className="text-sm text-emerald-700">✓ {message.text}</p> : <Alert>{message.text}</Alert>)}
        {hasPassword && (
          <Field id="pw-current" label="Senha atual" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
        )}
        <Field id="pw-new" label="Nova senha" type="password" autoComplete="new-password" hint="Mínimo de 8 caracteres." value={next} onChange={(e) => setNext(e.target.value)} />
        <Button type="submit" loading={loading} disabled={(hasPassword && !current) || !next}>
          {hasPassword ? "Alterar senha" : "Criar senha"}
        </Button>
      </form>
    </Card>
  );
}

export function DataCard() {
  const { activeWorkspace } = useAuth();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function get(path: string, name: string) {
    setError(null);
    setBusy(path);
    try {
      await downloadFile(path, name);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível exportar.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Seus dados</h2>
      <p className="mt-1 text-sm text-zinc-500">
        Exporta o contexto ativo{activeWorkspace ? ` (${workspaceLabel(activeWorkspace)})` : ""}. Guarde o backup em um
        lugar seguro: ele contém suas finanças.
      </p>
      {error && (
        <div className="mt-3">
          <Alert>{error}</Alert>
        </div>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <SecondaryButton onClick={() => get("/export/transactions.csv", "porquinho-transacoes.csv")} disabled={busy !== null}>
          {busy === "/export/transactions.csv" ? "Gerando…" : "Transações (planilha CSV)"}
        </SecondaryButton>
        <SecondaryButton onClick={() => get("/export/backup.json", "porquinho-backup.json")} disabled={busy !== null}>
          {busy === "/export/backup.json" ? "Gerando…" : "Backup completo (JSON)"}
        </SecondaryButton>
      </div>
      <p className="mt-2 text-xs text-zinc-500">O CSV abre direto no Excel/Google Planilhas (separador “;”, vírgula decimal).</p>
    </Card>
  );
}
