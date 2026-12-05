import Link from "next/link";
import type { ReactNode } from "react";

import { display } from "@/components/landing/fonts";
import { SiteFooter } from "@/components/landing/site-footer";
import { SiteHeader } from "@/components/landing/site-header";

export const UPDATED_AT = "28 de novembro de 2026";
// Quem hospeda é o responsável pelos dados daquela cópia (ver docs/hospedar-no-computador.md).
export const CONTROLLER = process.env.NEXT_PUBLIC_CONTROLLER_NAME || "Pierre Sousa";
export const CONTACT_EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || null;

export function Contact() {
  return CONTACT_EMAIL ? (
    <a href={`mailto:${CONTACT_EMAIL}`} className="font-medium text-brand-700 underline underline-offset-2">
      {CONTACT_EMAIL}
    </a>
  ) : (
    <>respondendo a qualquer e-mail enviado pelo Porquinho</>
  );
}

export function LegalPage({
  title,
  intro,
  children,
  updatedAt = UPDATED_AT,
}: {
  title: string;
  intro: ReactNode;
  children: ReactNode;
  updatedAt?: string;
}) {
  return (
    <div className={`${display.variable} min-h-dvh bg-paper text-plum`}>
      <SiteHeader />
      <main className="mx-auto max-w-2xl px-5 pb-24 pt-6 sm:px-8">
        <Link href="/" className="text-sm text-plum/60 hover:text-plum">Voltar para o início</Link>
        <h1 className="mt-4 font-display text-4xl font-extrabold tracking-[-0.03em] sm:text-5xl">{title}</h1>
        <p className="mt-3 text-sm text-plum/55">Atualizado em {updatedAt}</p>
        <div className="mt-8 rounded-2xl bg-brand-50 p-5 leading-relaxed text-plum/85 ring-1 ring-brand-200">{intro}</div>
        <div className="legal mt-10">{children}</div>
      </main>
      <SiteFooter />
    </div>
  );
}
