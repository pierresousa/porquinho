import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { display } from "@/components/landing/fonts";
import { SiteFooter } from "@/components/landing/site-footer";
import { SiteHeader } from "@/components/landing/site-header";
import { ActiveUsers } from "@/components/landing/active-users";
import { StatementHero } from "@/components/landing/statement-hero";
import { SITE_DESCRIPTION, SITE_NAME, SITE_TAGLINE, SITE_URL } from "@/lib/site";

const TITLE = `${SITE_NAME}: controle financeiro a partir do seu extrato`;
const DESCRIPTION =
  "Envie o extrato do Nubank, Itaú, Inter, Bradesco, Banco do Brasil, Santander, C6, Sicoob ou Caixa e veja " +
  "para onde vai o seu dinheiro, quanto sobra no mês e quanto cabe naquela compra parcelada. Para você, para " +
  "a família e para seus investimentos. Grátis.";

export const metadata: Metadata = {
  title: { absolute: TITLE },
  description: DESCRIPTION,
  alternates: { canonical: "/" },
  openGraph: { title: `${SITE_NAME} · ${SITE_TAGLINE}`, description: DESCRIPTION, url: "/" },
  twitter: { title: `${SITE_NAME} · ${SITE_TAGLINE}`, description: DESCRIPTION },
};

// A página é refeita no máximo uma vez por hora (o número de pessoas ativas vem da API).
export const revalidate = 3600;

/** Pessoas que usaram de verdade nos últimos 30 dias. Se a API demorar (Render acordando), a página sai sem o número. */
async function activeUsers(): Promise<number | null> {
  const api = (process.env.API_INTERNAL_URL ?? "http://localhost:8000").replace(/\/$/, "");
  try {
    const resp = await fetch(`${api}/api/v1/public/stats`, {
      next: { revalidate: 3600 },
      signal: AbortSignal.timeout(5000),
    });
    if (!resp.ok) return null;
    const data = (await resp.json()) as { active_users: number };
    return typeof data.active_users === "number" ? data.active_users : null;
  } catch {
    return null;
  }
}

// Dados estruturados (schema.org) para os buscadores entenderem o que é o site.
const JSON_LD = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebSite",
      "@id": `${SITE_URL}/#site`,
      url: `${SITE_URL}/`,
      name: SITE_NAME,
      alternateName: "Porquinho",
      inLanguage: "pt-BR",
    },
    {
      "@type": "WebApplication",
      "@id": `${SITE_URL}/#app`,
      name: SITE_NAME,
      url: `${SITE_URL}/`,
      description: SITE_DESCRIPTION,
      applicationCategory: "FinanceApplication",
      operatingSystem: "Web, Android, iOS",
      inLanguage: "pt-BR",
      isAccessibleForFree: true,
      offers: { "@type": "Offer", price: "0", priceCurrency: "BRL" },
      featureList: [
        "Importação de extratos e faturas (PDF, CSV, OFX)",
        "Categorização automática que aprende com você",
        "Orçamento familiar compartilhado",
        "Simulador de compras parceladas",
        "Ações, FIIs e imposto de renda mensal",
        "Criptomoedas por endereço público",
        "Divisão de despesas com amigos",
      ],
    },
  ],
};

const BANKS = ["Itaú", "Nubank", "Inter", "Bradesco", "Banco do Brasil", "Santander", "C6", "Sicoob", "Caixa"];

const STEPS = [
  {
    title: "Envie o extrato",
    text: "PDF, CSV ou OFX da conta e do cartão. O arquivo é lido na hora e descartado: guardamos só os lançamentos.",
  },
  {
    title: "Confira as categorias",
    text: "Mercado, delivery, transporte, salário, PLR, hora extra… Quando você corrige uma, o Porquinho aprende para a próxima.",
  },
  {
    title: "Planeje o mês",
    text: "Defina uma meta de economia e acompanhe quanto ainda pode gastar sem encostar no salário inteiro.",
  },
];

function Feature({ title, children, className = "" }: { title: string; children: ReactNode; className?: string }) {
  return (
    <div className={className}>
      <h3 className="font-display text-lg font-bold text-plum">{title}</h3>
      <p className="mt-1.5 text-[15px] leading-relaxed text-plum/70">{children}</p>
    </div>
  );
}

export default async function LandingPage() {
  const active = await activeUsers();
  return (
    <div className={`${display.variable} min-h-dvh bg-paper text-plum`}>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD) }} />
      <SiteHeader />

      <main>
        {/* Hero */}
        <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-8 sm:px-8 lg:grid-cols-[1.1fr_1fr] lg:pt-14">
          <div className="max-w-xl">
            <h1 className="font-display text-[clamp(2.6rem,6vw,4.4rem)] font-extrabold leading-[0.98] tracking-[-0.035em]">
              Seu extrato vira um plano.
            </h1>
            <p className="mt-6 text-lg leading-relaxed text-plum/75">
              Envie o extrato do banco e do cartão. O Porquinho Finance organiza cada gasto, mostra quanto sobra no mês e
              responde a pergunta que importa antes de passar o cartão: cabe no meu salário?
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                href="/cadastro"
                className="rounded-full bg-brand-600 px-6 py-3 text-base font-semibold text-white shadow-[0_10px_24px_-10px_rgba(212,42,99,0.7)] hover:bg-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-plum"
              >
                Criar conta grátis
              </Link>
              <Link href="/login" className="rounded-full px-5 py-3 text-base font-medium text-plum hover:bg-brand-100">
                Já tenho conta
              </Link>
            </div>
            <ActiveUsers initial={active} />
            <p className="mt-8 text-sm text-plum/60">
              Lê extratos de{" "}
              {BANKS.map((bank, i) => (
                <span key={bank}>
                  <strong className="font-semibold text-plum/85">{bank}</strong>
                  {i < BANKS.length - 2 ? ", " : i === BANKS.length - 2 ? " e " : "."}
                </span>
              ))}
            </p>
          </div>
          <StatementHero />
        </section>

        {/* Como funciona: é mesmo uma sequência */}
        <section id="como-funciona" className="scroll-mt-6 bg-white">
          <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
            <h2 className="max-w-2xl font-display text-3xl font-bold tracking-tight sm:text-4xl">
              Três passos entre o arquivo do banco e um mês sem susto.
            </h2>
            <ol className="mt-12 grid gap-10 md:grid-cols-3">
              {STEPS.map((step, i) => (
                <li key={step.title} className="relative pl-14">
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-0 flex h-10 w-10 items-center justify-center rounded-full bg-brand-100 font-display text-lg font-bold text-brand-700"
                  >
                    {i + 1}
                  </span>
                  <h3 className="font-display text-xl font-bold">{step.title}</h3>
                  <p className="mt-2 leading-relaxed text-plum/70">{step.text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Recursos */}
        <section id="recursos" className="mx-auto max-w-6xl scroll-mt-6 px-5 py-20 sm:px-8">
          <h2 className="max-w-2xl font-display text-3xl font-bold tracking-tight sm:text-4xl">
            Do cafezinho ao Bitcoin, tudo no mesmo lugar.
          </h2>

          <div className="mt-12 grid gap-6 lg:grid-cols-[1.25fr_1fr]">
            {/* O destaque: simulador */}
            <div className="rounded-3xl bg-plum p-7 text-white sm:p-9">
              <h3 className="font-display text-2xl font-bold">Simulador de compras</h3>
              <p className="mt-2 max-w-md leading-relaxed text-white/75">
                Antes de parcelar, veja o peso da compra na sua promessa de salário: agora e em cada mês até a última
                parcela.
              </p>
              <div className="mt-7 rounded-2xl bg-white/8 p-5 ring-1 ring-white/15">
                <div className="flex items-baseline justify-between gap-4">
                  <p className="font-medium">Geladeira em 10x</p>
                  <p className="font-display text-xl font-bold tabular-nums">R$ 389/mês</p>
                </div>
                <div className="mt-4 flex h-24 items-end gap-1.5" aria-hidden="true">
                  {[62, 64, 63, 66, 65, 64, 66, 65, 63, 64, 48, 47].map((h, i) => (
                    <div key={i} className="flex flex-1 flex-col justify-end gap-0.5">
                      {i < 10 && <div className="rounded-sm bg-coin" style={{ height: 10 }} />}
                      <div className="rounded-sm bg-white/30" style={{ height: h }} />
                    </div>
                  ))}
                </div>
                <p className="mt-3 text-sm text-white/75">
                  Compromete 6% do salário até setembro. Depois, o espaço volta para a meta de economia.
                </p>
              </div>
            </div>

            <div className="grid content-start gap-8 rounded-3xl bg-white p-7 ring-1 ring-plum/8 sm:p-9">
              <Feature title="Família e grupos">
                Crie um espaço compartilhado para o orçamento da casa. Cada um envia os próprios extratos e todos
                enxergam o mesmo mês.
              </Feature>
              <Feature title="Divisão de despesas">
                Viagem, churrasco, república: cada um lança o que pagou e o Porquinho diz quem paga quem. Amigos
                convidados veem só a divisão.
              </Feature>
              <Feature title="Relatórios e projeção">
                Para onde foi o dinheiro em cada categoria e como o ano termina se nada mudar.
              </Feature>
            </div>
          </div>

          <div className="mt-6 grid gap-x-10 gap-y-8 rounded-3xl bg-brand-50 p-7 sm:grid-cols-2 sm:p-9 lg:grid-cols-4">
            <Feature title="Reserva de emergência">
              Saldo, aportes e rendimentos, com a parte de cada pessoa visível para a família toda.
            </Feature>
            <Feature title="Ações e FIIs">
              Preço médio com taxas, desdobramentos, proventos e o cálculo do imposto do mês, com a isenção dos R$ 20 mil.
            </Feature>
            <Feature title="Criptomoedas">
              Cole o endereço público da carteira: o Porquinho procura em várias redes, calcula o preço médio por
              período e avisa sobre golpes.
            </Feature>
            <Feature title="Financiamentos">
              Importe o demonstrativo do Sicoob ou da Caixa e veja saldo devedor, parcelas pagas e quanto falta.
            </Feature>
          </div>
        </section>

        {/* Privacidade */}
        <section id="privacidade" className="scroll-mt-6 bg-plum text-white">
          <div className="mx-auto grid max-w-6xl gap-12 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.2fr]">
            <div>
              <h2 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">
                Seu extrato não fica guardado.
              </h2>
              <p className="mt-4 max-w-md leading-relaxed text-white/75">
                Dinheiro é assunto íntimo. Por isso o Porquinho guarda o mínimo, não vende nada e diz com clareza onde
                cada dado mora.
              </p>
              <div className="mt-8 flex flex-wrap gap-3 text-sm">
                <Link href="/privacidade" className="rounded-full bg-white px-5 py-2.5 font-semibold text-plum hover:bg-brand-50">
                  Ler a política de privacidade
                </Link>
                <Link href="/termos" className="rounded-full px-5 py-2.5 font-medium text-white ring-1 ring-white/30 hover:bg-white/10">
                  Termos de uso
                </Link>
              </div>
            </div>
            <dl className="grid gap-8 sm:grid-cols-2">
              <div>
                <dt className="font-display text-lg font-bold">O arquivo é lido e descartado</dt>
                <dd className="mt-1.5 leading-relaxed text-white/70">
                  PDFs e planilhas são processados só na memória. Ficam salvos apenas data, descrição, valor e categoria
                  de cada lançamento.
                </dd>
              </div>
              <div>
                <dt className="font-display text-lg font-bold">Ninguém compra seus dados</dt>
                <dd className="mt-1.5 leading-relaxed text-white/70">
                  Sem anúncios, sem venda e sem repasse a terceiros. Os dados ficam num banco de dados no Neon, sob
                  controle do mantenedor do Porquinho.
                </dd>
              </div>
              <div>
                <dt className="font-display text-lg font-bold">Sem chave, sem senha do banco</dt>
                <dd className="mt-1.5 leading-relaxed text-white/70">
                  O Porquinho nunca pede a senha do banco nem a chave da carteira cripto. Basta o extrato e o endereço
                  público.
                </dd>
              </div>
              <div>
                <dt className="font-display text-lg font-bold">Grátis e de código aberto</dt>
                <dd className="mt-1.5 leading-relaxed text-white/70">
                  Sem fins lucrativos e sem planos pagos. O código está no GitHub e você pode hospedar a sua própria
                  cópia, na internet ou no seu computador.
                </dd>
              </div>
              <div>
                <dt className="font-display text-lg font-bold">Open Finance com a sua chave</dt>
                <dd className="mt-1.5 leading-relaxed text-white/70">
                  Opcional: conecte o seu Meu Pluggy e os bancos entram sozinhos. Só leitura, com a sua credencial
                  guardada criptografada.
                </dd>
              </div>
              <div>
                <dt className="font-display text-lg font-bold">Senha protegida</dt>
                <dd className="mt-1.5 leading-relaxed text-white/70">
                  Sua senha é guardada com Argon2, um código que não pode ser revertido. Com o Google, nem existe senha
                  aqui.
                </dd>
              </div>
            </dl>
          </div>
        </section>

        {/* Chamada final */}
        <section className="mx-auto max-w-6xl px-5 py-24 text-center sm:px-8">
          <h2 className="mx-auto max-w-2xl font-display text-[clamp(2rem,4.5vw,3.2rem)] font-extrabold leading-tight tracking-[-0.03em]">
            O próximo salário já pode chegar com destino.
          </h2>
          <p className="mx-auto mt-4 max-w-lg text-lg text-plum/70">
            Crie sua conta no Porquinho Finance, envie o extrato do último mês e veja o resultado em poucos minutos.
          </p>
          <Link
            href="/cadastro"
            className="mt-8 inline-block rounded-full bg-brand-600 px-7 py-3.5 text-base font-semibold text-white hover:bg-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-plum"
          >
            Criar conta grátis
          </Link>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}
