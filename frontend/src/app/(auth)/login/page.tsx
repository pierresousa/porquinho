"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { GoogleButton, useLoginErrorFromUrl } from "@/components/auth/google-button";
import { Alert, Button, Field } from "@/components/ui";
import { useSubmit } from "@/components/use-submit";
import { useAuth } from "@/lib/auth-context";
import { safeNext, withNext } from "@/lib/next-url";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [next, setNext] = useState<string | null>(null);
  useEffect(() => setNext(safeNext()), []);
  const [password, setPassword] = useState("");
  const urlError = useLoginErrorFromUrl();

  const { submitting, error, slow, onSubmit } = useSubmit(async () => {
    await login(email, password);
    router.replace(safeNext() ?? "/dashboard");
  });

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <h1 className="text-lg font-semibold">Entrar</h1>
      {(error ?? urlError) && <Alert>{error ?? urlError}</Alert>}
      <GoogleButton />
      <p className="text-center text-xs leading-relaxed text-zinc-500">
        Ao entrar com o Google pela primeira vez, você concorda com os{" "}
        <Link href="/termos" className="underline underline-offset-2 hover:text-zinc-700">termos de uso</Link> e a{" "}
        <Link href="/privacidade" className="underline underline-offset-2 hover:text-zinc-700">política de privacidade</Link>.
      </p>
      <Field
        id="email"
        label="E-mail"
        type="email"
        autoComplete="email"
        inputMode="email"
        required
        value={email}
        onChange={(e) => setEmail(e.target.value)}
      />
      <Field
        id="password"
        label="Senha"
        type="password"
        autoComplete="current-password"
        required
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />
      <div className="-mt-2 text-right">
        <Link href="/esqueci-senha" className="text-xs font-medium text-brand-600 hover:text-brand-700">
          Esqueci minha senha
        </Link>
      </div>
      <Button type="submit" loading={submitting} className="w-full">
        Entrar
      </Button>
      {slow && (
        <p className="text-center text-xs text-zinc-500">
          Acordando o servidor… pode levar até um minuto no primeiro acesso.
        </p>
      )}
      <p className="text-center text-sm text-zinc-500">
        Ainda não tem conta?{" "}
        <Link href={withNext("/cadastro", next)} className="font-medium text-brand-600 hover:text-brand-700">
          Criar conta
        </Link>
      </p>
    </form>
  );
}
