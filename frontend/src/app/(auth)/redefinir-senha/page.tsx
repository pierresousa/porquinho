"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Alert, Button, Field } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { TokenResponse } from "@/lib/types";

export default function ResetPasswordPage() {
  const { signInWithToken } = useAuth();
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const value = new URLSearchParams(window.location.search).get("token");
    setToken(value);
    // Tira o token da barra de endereços (não fica no histórico nem em capturas de tela).
    if (value) window.history.replaceState(null, "", "/redefinir-senha");
  }, []);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (password.length < 8) return setError("A senha precisa ter pelo menos 8 caracteres.");
    if (password !== confirm) return setError("As senhas não conferem.");
    setLoading(true);
    try {
      const tokens = await api<TokenResponse>("/auth/reset-password", {
        method: "POST",
        json: { token, new_password: password },
        auth: false,
      });
      await signInWithToken(tokens.access_token);
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível redefinir a senha.");
      setLoading(false);
    }
  }

  if (token === null) {
    return (
      <div className="space-y-3 text-sm">
        <h1 className="text-lg font-semibold">Redefinir senha</h1>
        <p className="text-zinc-600">Abra esta página pelo link que enviamos por e-mail.</p>
        <Link href="/esqueci-senha" className="font-medium text-brand-600">
          Pedir um novo link
        </Link>
      </div>
    );
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <h1 className="text-lg font-semibold">Criar nova senha</h1>
      {error && <Alert>{error}</Alert>}
      <Field id="reset-password" label="Nova senha" type="password" autoComplete="new-password" hint="Mínimo de 8 caracteres." value={password} onChange={(e) => setPassword(e.target.value)} />
      <Field id="reset-confirm" label="Repita a nova senha" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      <Button type="submit" loading={loading} className="w-full">
        Salvar e entrar
      </Button>
      <p className="text-xs text-zinc-500">Por segurança, as sessões abertas em outros aparelhos serão encerradas.</p>
    </form>
  );
}
