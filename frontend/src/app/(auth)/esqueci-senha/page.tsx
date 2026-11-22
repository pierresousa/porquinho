"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { GoogleButton } from "@/components/auth/google-button";
import { Alert, Button, Field } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { useAuthProviders } from "@/lib/queries";

export default function ForgotPasswordPage() {
  const providers = useAuthProviders();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const emailEnabled = providers.data?.password_reset_email ?? true;

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (!email.includes("@")) return setError("Informe o e-mail da sua conta.");
    setLoading(true);
    try {
      const res = await api<{ message: string }>("/auth/forgot-password", { method: "POST", json: { email }, auth: false });
      setSent(res.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível enviar agora. Tente de novo.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold">Esqueci minha senha</h1>
      {sent ? (
        <div className="space-y-3 text-sm text-zinc-600">
          <p className="rounded-xl bg-emerald-50 px-3.5 py-2.5 text-emerald-800">✓ {sent}</p>
          <p>O link vale 30 minutos. Confira também a caixa de spam.</p>
        </div>
      ) : (
        <>
          {!emailEnabled && (
            <p className="rounded-xl bg-amber-50 px-3.5 py-2.5 text-sm text-amber-800">
              O envio de e-mails ainda não foi configurado neste servidor. Se a sua conta usa um e-mail do Google, entre
              com o Google abaixo e defina uma nova senha em Configurações.
            </p>
          )}
          <GoogleButton label="Entrar com Google" />
          <form onSubmit={onSubmit} className="space-y-4" noValidate>
            {error && <Alert>{error}</Alert>}
            <p className="text-sm text-zinc-500">Enviaremos um link para você criar uma nova senha.</p>
            <Field id="forgot-email" label="E-mail" type="email" autoComplete="email" inputMode="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            <Button type="submit" loading={loading} className="w-full" disabled={!emailEnabled}>
              Enviar link
            </Button>
          </form>
        </>
      )}
      <p className="text-center text-sm text-zinc-500">
        <Link href="/login" className="font-medium text-brand-600 hover:text-brand-700">
          Voltar para o login
        </Link>
      </p>
    </div>
  );
}
