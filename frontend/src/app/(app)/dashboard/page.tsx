"use client";

import Link from "next/link";
import { useState } from "react";

import { CategoryBreakdown } from "@/components/dashboard/category-breakdown";
import { GoalCard } from "@/components/dashboard/goal-card";
import { MembersCards } from "@/components/dashboard/members-card";
import { AnomaliesCard, BudgetsSummaryCard, MonthCloseBanner, ReviewNudge } from "@/components/insights/dashboard-cards";
import { RemindersCard } from "@/components/insights/reminders-card";
import { MonthlyChart } from "@/components/dashboard/monthly-chart";
import { PaceChart } from "@/components/dashboard/pace-chart";
import { MonthPicker } from "@/components/month-picker";
import { Card, PageHeader } from "@/components/ui";
import { useAuth, workspaceLabel } from "@/lib/auth-context";
import { addMonths, formatBRL, formatPercent, monthRange } from "@/lib/format";
import { useDashboard } from "@/lib/queries";

const NEXT_STEPS = [
  { title: "Cadastre suas contas", text: "Conta corrente, cartão ou dinheiro.", href: "/configuracoes#contas" },
  { title: "Importe um extrato", text: "Nubank ou Itaú, em CSV, OFX ou PDF.", href: "/importar" },
  { title: "Defina sua meta", text: "Quanto da renda você quer poupar.", href: "#meta" },
];

export default function DashboardPage() {
  const { user, activeWorkspace } = useAuth();
  const [month, setMonth] = useState(() => addMonths(new Date(), 0));
  const range = monthRange(month);
  const dashboard = useDashboard({ date_from: range.from, date_to: range.to });
  const data = dashboard.data;
  const firstName = user?.name.split(" ")[0] ?? "";
  const net = data ? Number(data.net) : 0;
  const monthKey = range.from.slice(0, 7);
  const now = new Date();
  const currentKey = monthRange(now).from.slice(0, 7);
  const isCurrent = monthKey === currentKey;
  const lastMonthKey = monthRange(addMonths(now, -1)).from.slice(0, 7);

  const stats = [
    { label: "Ganhos", value: data ? formatBRL(data.income) : "—", tone: "text-zinc-900" },
    { label: "Despesas", value: data ? formatBRL(data.expense) : "—", tone: "text-zinc-900" },
    { label: "Saldo", value: data ? formatBRL(data.net) : "—", tone: net < 0 ? "text-rose-600" : "text-zinc-900" },
    {
      label: "Economia",
      // Economia de verdade: o que sobrou do que já entrou (a meta pode usar o salário prometido).
      value: data && Number(data.income) > 0 ? formatPercent(Number(data.net) / Number(data.income)) : "—",
      tone: "text-brand-700",
    },
  ];

  return (
    <>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <PageHeader
          title={`Olá, ${firstName}`}
          subtitle={activeWorkspace ? `Visão de ${workspaceLabel(activeWorkspace)}` : undefined}
        />
        <MonthPicker month={month} onChange={setMonth} />
      </div>

      {isCurrent && <RemindersCard />}
      {isCurrent && now.getDate() <= 10 && <MonthCloseBanner month={lastMonthKey} />}
      {isCurrent && <ReviewNudge month={currentKey} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map((stat) => (
          <Card key={stat.label} className="p-4">
            <p className="text-xs font-medium text-zinc-500">{stat.label}</p>
            <p className={`mt-1 truncate text-xl font-semibold ${stat.tone}`}>{stat.value}</p>
          </Card>
        ))}
      </div>

      {dashboard.isError && (
        <Card className="mt-4">
          <p className="text-sm text-red-600">Não foi possível carregar o dashboard.</p>
        </Card>
      )}

      {data && data.transactions === 0 && data.monthly.every((m) => Number(m.income) === 0 && Number(m.expense) === 0) ? (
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
      ) : null}

      {data && (
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <div id="meta" className="scroll-mt-24">
            <GoalCard data={data} />
          </div>
          <PaceChart data={data} />
          {isCurrent && <AnomaliesCard />}
          {isCurrent && <BudgetsSummaryCard month={monthKey} />}
          <MonthlyChart data={data} />
          <CategoryBreakdown data={data} />
          {activeWorkspace?.type === "group" && <MembersCards range={{ date_from: range.from, date_to: range.to }} />}
          <div className="flex flex-wrap gap-x-5 gap-y-2 text-sm lg:col-span-2">
            <Link href="/relatorios" className="font-medium text-brand-600">
              Ver o ano inteiro em Relatórios →
            </Link>
            <Link href="/planejamento" className="font-medium text-brand-600">
              Projeção dos próximos meses →
            </Link>
            {!isCurrent && (
              <Link href={`/fechamento?mes=${monthKey}`} className="font-medium text-brand-600">
                Fechamento deste mês →
              </Link>
            )}
          </div>
        </div>
      )}
    </>
  );
}
