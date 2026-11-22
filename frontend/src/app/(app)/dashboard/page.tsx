"use client";

import Link from "next/link";
import { useMemo } from "react";

import { Card, PageHeader } from "@/components/ui";
import { useAuth, workspaceLabel } from "@/lib/auth-context";
import { formatBRL, formatMonth, monthRange } from "@/lib/format";
import { useTransactions } from "@/lib/queries";

const NEXT_STEPS = [
  { title: "Cadastre suas contas", text: "Conta corrente, cartão ou dinheiro.", href: "/configuracoes#contas" },
  { title: "Lance suas transações", text: "À mão agora; importação na Fase 3.", href: "/transacoes" },
  { title: "Defina sua meta", text: "Quanto da renda você quer poupar (Fase 5).", href: "/configuracoes" },
];

export default function DashboardPage() {
  const { user, activeWorkspace } = useAuth();
  const firstName = user?.name.split(" ")[0] ?? "";
  const month = useMemo(() => new Date(), []);
  const range = monthRange(month);

  // Só os totais: limit=1 evita trazer a lista inteira.
  const { data } = useTransactions({ date_from: range.from, date_to: range.to, limit: 1 });
  const totals = data?.totals;

  const stats = [
    { label: "Ganhos do mês", value: totals?.income, tone: "text-emerald-600" },
    { label: "Despesas do mês", value: totals?.expense, tone: "text-rose-600" },
    {
      label: "Saldo",
      value: totals?.net,
      tone: totals && Number(totals.net) < 0 ? "text-rose-600" : "text-zinc-900",
    },
    { label: "Meta de economia", value: undefined, tone: "text-brand-600" },
  ];

  return (
    <>
      <PageHeader
        title={`Olá, ${firstName}`}
        subtitle={`${activeWorkspace ? workspaceLabel(activeWorkspace) : ""} · ${formatMonth(month)}`}
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map((stat) => (
          <Card key={stat.label} className="p-4">
            <p className="text-xs font-medium text-zinc-500">{stat.label}</p>
            <p className={`mt-1 truncate text-xl font-semibold ${stat.tone}`}>
              {stat.value !== undefined ? formatBRL(stat.value) : "—"}
            </p>
          </Card>
        ))}
      </div>

      {data && data.total === 0 && (
        <Card className="mt-6">
          <h2 className="text-base font-semibold">Primeiros passos</h2>
          <ol className="mt-4 grid gap-3 sm:grid-cols-3">
            {NEXT_STEPS.map((step, i) => (
              <li key={step.title}>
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
      )}

      {data && data.total > 0 && (
        <Card className="mt-6">
          <p className="text-sm text-zinc-600">
            {data.total} lançamento{data.total === 1 ? "" : "s"} neste mês.{" "}
            <Link href="/transacoes" className="font-semibold text-brand-600">
              Ver transações →
            </Link>
          </p>
          <p className="mt-1 text-xs text-zinc-500">Gráficos e meta de economia chegam na Fase 5.</p>
        </Card>
      )}
    </>
  );
}
