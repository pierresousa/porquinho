"use client";

import Link from "next/link";

import { Card, PageHeader } from "@/components/ui";
import { useAuth, workspaceLabel } from "@/lib/auth-context";

const STATS = [
  { label: "Ganhos do mês", tone: "text-emerald-600" },
  { label: "Despesas do mês", tone: "text-rose-600" },
  { label: "Saldo", tone: "text-zinc-900" },
  { label: "Meta de economia", tone: "text-brand-600" },
];

const NEXT_STEPS = [
  { title: "Importe um extrato", text: "Nubank e Itaú em CSV, OFX ou PDF.", href: "/importar" },
  { title: "Revise as categorias", text: "Cada correção ensina o Porquinho.", href: "/transacoes" },
  { title: "Defina sua meta", text: "Quanto da renda você quer poupar.", href: "/configuracoes" },
];

export default function DashboardPage() {
  const { user, activeWorkspace } = useAuth();
  const firstName = user?.name.split(" ")[0] ?? "";
  const month = new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric" }).format(
    new Date(),
  );

  return (
    <>
      <PageHeader
        title={`Olá, ${firstName}`}
        subtitle={`${activeWorkspace ? workspaceLabel(activeWorkspace) : ""} · ${month}`}
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {STATS.map((stat) => (
          <Card key={stat.label} className="p-4">
            <p className="text-xs font-medium text-zinc-500">{stat.label}</p>
            <p className={`mt-1 text-xl font-semibold ${stat.tone}`}>—</p>
          </Card>
        ))}
      </div>

      <Card className="mt-6">
        <h2 className="text-base font-semibold">Primeiros passos</h2>
        <p className="mt-1 text-sm text-zinc-500">
          Os números aparecem assim que houver transações neste contexto.
        </p>
        <ol className="mt-4 grid gap-3 sm:grid-cols-3">
          {NEXT_STEPS.map((step, i) => (
            <li key={step.href}>
              <Link
                href={step.href}
                className="flex h-full gap-3 rounded-xl border border-zinc-200 p-3 transition hover:border-brand-300 hover:bg-brand-50/50"
              >
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-100 text-xs font-semibold text-brand-700">
                  {i + 1}
                </span>
                <span>
                  <span className="block text-sm font-medium">{step.title}</span>
                  <span className="block text-xs text-zinc-500">{step.text}</span>
                </span>
              </Link>
            </li>
          ))}
        </ol>
      </Card>
    </>
  );
}
