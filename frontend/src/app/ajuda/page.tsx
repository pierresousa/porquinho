import type { Metadata } from "next";
import Link from "next/link";

import { HelpBrowser } from "@/components/help/help-browser";
import { display } from "@/components/landing/fonts";
import { Contact } from "@/components/landing/legal-page";
import { SiteFooter } from "@/components/landing/site-footer";
import { SiteHeader } from "@/components/landing/site-header";
import { HELP_TOPICS } from "@/content/help";

export const metadata: Metadata = {
  title: "Ajuda",
  description:
    "Como usar o Porquinho Finance: importar extratos, categorias, caixinhas, objetivos, cartões, investimentos, imposto de renda e mais. Resumo rápido e explicação detalhada.",
  alternates: { canonical: "/ajuda" },
};

// Perguntas frequentes para os buscadores (o resumo "em 1 minuto" de cada tópico).
const FAQ_LD = {
  "@context": "https://schema.org",
  "@type": "FAQPage",
  mainEntity: HELP_TOPICS.map((t) => ({
    "@type": "Question",
    name: `Como funciona: ${t.title}?`,
    acceptedAnswer: { "@type": "Answer", text: t.quick.join(" ") },
  })),
};

export default function HelpPage() {
  return (
    <div className={`${display.variable} min-h-dvh bg-paper text-plum`}>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(FAQ_LD) }} />
      <SiteHeader />
      <main className="mx-auto max-w-3xl px-5 pb-24 pt-6 sm:px-8">
        <Link href="/" className="text-sm text-plum/60 hover:text-plum">Voltar para o início</Link>
        <h1 className="mt-4 font-display text-4xl font-extrabold tracking-[-0.03em] sm:text-5xl">Ajuda</h1>
        <p className="mt-3 max-w-xl text-lg leading-relaxed text-plum/75">
          Cada assunto tem um resumo para usar já (<strong className="font-semibold text-plum">em 1 minuto</strong>) e,
          logo abaixo, a explicação completa para quem quer entender como funciona.
        </p>
        <HelpBrowser />
        <p className="mt-16 text-sm text-plum/60">
          Não achou o que procurava? Fale conosco <Contact />.
        </p>
      </main>
      <SiteFooter />
    </div>
  );
}
