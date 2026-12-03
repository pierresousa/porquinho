"use client";

import Link from "next/link";

import { PiggyLogo } from "@/components/icons";
import { useAuth } from "@/lib/auth-context";

export function SiteHeader() {
  const { status } = useAuth();
  return (
    <header className="mx-auto flex w-full max-w-6xl items-center gap-4 px-5 py-5 sm:px-8">
      <Link href="/" aria-label="Porquinho Finance, página inicial" className="flex items-center gap-2.5 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-600">
        <PiggyLogo className="h-9 w-9" />
        <span className="font-display text-xl font-bold tracking-tight text-plum">
          Porquinho <span className="font-semibold text-brand-600">Finance</span>
        </span>
      </Link>
      <nav className="ml-auto hidden items-center gap-6 text-sm text-plum/75 md:flex" aria-label="Seções">
        <a href="/#como-funciona" className="hover:text-plum">Como funciona</a>
        <a href="/#recursos" className="hover:text-plum">Recursos</a>
        <a href="/#privacidade" className="hover:text-plum">Privacidade</a>
        <Link href="/ajuda" className="hover:text-plum">Ajuda</Link>
      </nav>
      <div className="ml-auto flex items-center gap-2 md:ml-6">
        {status === "authenticated" ? (
          <Link href="/dashboard" className="rounded-full bg-plum px-4 py-2 text-sm font-semibold text-white hover:bg-plum/90">
            Abrir o Porquinho
          </Link>
        ) : (
          <>
            <Link href="/login" className="rounded-full px-3 py-2 text-sm font-medium text-plum hover:bg-brand-100">
              Entrar
            </Link>
            <Link href="/cadastro" className="rounded-full bg-plum px-4 py-2 text-sm font-semibold text-white hover:bg-plum/90">
              Criar conta
            </Link>
          </>
        )}
      </div>
    </header>
  );
}
