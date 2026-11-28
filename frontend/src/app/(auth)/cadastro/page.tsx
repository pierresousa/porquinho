"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { GoogleButton } from "@/components/auth/google-button";
import { Alert, Button, Field } from "@/components/ui";
import { useSubmit } from "@/components/use-submit";
import { useAuth } from "@/lib/auth-context";
import { safeNext, withNext } from "@/lib/next-url";

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [next, setNext] = useState<string | null>(null);
  useEffect(() => setNext(safeNext()), []);
  const [password, setPassword] = useState("");

  const { submitting, error, slow, onSubmit } = useSubmit(async () => {
    await register(name, email, password);
    router.replace(safeNext() ?? "/dashboard");
  });

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <h1 className="text-lg font-semibold">Criar conta</h1>
      <GoogleButton label="Criar conta com Google" />
      {error && <Alert>{error}</Alert>}
      <Field
        id="name"
        label="Nome"
        autoComplete="name"
        required
        minLength={2}
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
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
        autoComplete="new-password"
        required
        minLength={8}
        hint="Mínimo de 8 caracteres."
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />
      <Button type="submit" loading={submitting} className="w-full">
        Criar conta
      </Button>
      <p className="text-center text-xs leading-relaxed text-zinc-500">
        Ao criar a conta, com e-mail ou com o Google, você concorda com os{" "}
        <Link href="/termos" className="underline underline-offset-2 hover:text-zinc-700">termos de uso</Link> e a{" "}
        <Link href="/privacidade" className="underline underline-offset-2 hover:text-zinc-700">política de privacidade</Link>.
      </p>
      {slow && (
        <p className="text-center text-xs text-zinc-500">
          Acordando o servidor… pode levar até um minuto no primeiro acesso.
        </p>
      )}
      <p className="text-center text-sm text-zinc-500">
        Já tem conta?{" "}
        <Link href={withNext("/login", next)} className="font-medium text-brand-600 hover:text-brand-700">
          Entrar
        </Link>
      </p>
    </form>
  );
}
