"use client";

import Link from "next/link";
import { useState } from "react";

import { MonthPicker } from "@/components/month-picker";
import { Card, PageHeader } from "@/components/ui";
import { formatBRL, formatDayHeader, monthRange } from "@/lib/format";
import { useDueCalendar } from "@/lib/queries";
import type { DueEvent } from "@/lib/types";

const KIND: Record<DueEvent["kind"], { label: string; dot: string }> = {
  bill: { label: "Conta fixa", dot: "bg-sky-600" },
  card: { label: "Fatura", dot: "bg-brand-600" },
  financing: { label: "Prestação", dot: "bg-amber-600" },
  darf: { label: "DARF", dot: "bg-zinc-700" },
};
const WEEKDAYS = ["D", "S", "T", "Q", "Q", "S", "S"];

function StatusTag({ e }: { e: DueEvent }) {
  if (e.status === "paid") return <span className="text-xs font-medium text-emerald-700">Pago</span>;
  if (e.status === "past") return <span className="text-xs text-zinc-500">Venceu</span>;
  return e.estimated ? <span className="text-xs text-zinc-500">estimado</span> : null;
}

export default function CalendarPage() {
  const [month, setMonth] = useState(() => new Date());
  const key = monthRange(month).from.slice(0, 7);
  const { data, isLoading } = useDueCalendar(key);
  const [selected, setSelected] = useState<string | null>(null);

  const [y, m] = key.split("-").map(Number);
  const first = new Date(y, m - 1, 1);
  const days = new Date(y, m, 0).getDate();
  const now = new Date();
  const todayISO = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  const byDay = new Map<string, DueEvent[]>();
  for (const e of data?.events ?? []) byDay.set(e.date, [...(byDay.get(e.date) ?? []), e]);
  const listed = (data?.events ?? []).filter((e) => !selected || e.date === selected);
  const dates = [...new Set(listed.map((e) => e.date))];

  return (
    <>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <PageHeader title="Vencimentos" subtitle="Contas fixas, faturas, prestações e DARF. Aviso no celular na véspera." />
        <MonthPicker month={month} onChange={(d) => { setMonth(d); setSelected(null); }} />
      </div>

      {isLoading || !data ? (
        <div className="h-40 animate-pulse rounded-2xl bg-zinc-100" />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,22rem)_1fr]">
          <Card>
            <p className="text-sm text-zinc-500">Ainda a pagar no mês</p>
            <p className="text-2xl font-semibold tabular-nums">{formatBRL(data.total_due)}</p>
            <div className="mt-4 grid grid-cols-7 gap-1 text-center text-xs">
              {WEEKDAYS.map((d, i) => <span key={i} className="pb-1 text-zinc-400">{d}</span>)}
              {Array.from({ length: first.getDay() }, (_, i) => <span key={`b${i}`} />)}
              {Array.from({ length: days }, (_, i) => {
                const iso = `${key}-${String(i + 1).padStart(2, "0")}`;
                const evs = byDay.get(iso) ?? [];
                const active = selected === iso;
                return (
                  <button
                    key={iso}
                    type="button"
                    disabled={evs.length === 0}
                    onClick={() => setSelected(active ? null : iso)}
                    aria-pressed={active}
                    aria-label={`Dia ${i + 1}${evs.length ? `, ${evs.length} vencimento(s)` : ""}`}
                    className={`flex h-10 flex-col items-center justify-center rounded-lg ${
                      active ? "bg-brand-50 ring-2 ring-brand-600" : evs.length ? "bg-zinc-50 hover:bg-zinc-100" : ""
                    } ${iso === todayISO ? "font-bold text-brand-700" : "text-zinc-700"}`}
                  >
                    {i + 1}
                    <span className="mt-0.5 flex gap-0.5">
                      {evs.slice(0, 4).map((e) => <span key={e.key} className={`h-1.5 w-1.5 rounded-full ${KIND[e.kind].dot}`} />)}
                    </span>
                  </button>
                );
              })}
            </div>
            <ul className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-xs text-zinc-600">
              {Object.values(KIND).map((k) => (
                <li key={k.label} className="flex items-center gap-1.5"><span className={`h-2 w-2 rounded-full ${k.dot}`} />{k.label}</li>
              ))}
            </ul>
          </Card>

          <Card>
            {data.events.length === 0 ? (
              <p className="text-sm text-zinc-600">
                Nada vence neste mês. Cadastre contas fixas em{" "}
                <Link href="/planejamento?aba=contas" className="font-medium text-brand-600">Planejamento</Link>.
              </p>
            ) : (
              <>
                {selected && (
                  <button type="button" onClick={() => setSelected(null)} className="mb-2 text-xs font-medium text-brand-600">
                    Mostrar o mês todo
                  </button>
                )}
                <div className="space-y-4">
                  {dates.map((d) => (
                    <section key={d}>
                      <h2 className="text-sm font-semibold text-zinc-700">{formatDayHeader(d)}</h2>
                      <ul className="mt-1 divide-y divide-zinc-100">
                        {listed.filter((e) => e.date === d).map((e) => (
                          <li key={e.key}>
                            <Link href={e.url} className="flex items-start justify-between gap-3 py-2 text-sm hover:bg-zinc-50">
                              <span className="flex min-w-0 items-start gap-2">
                                <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${KIND[e.kind].dot}`} aria-hidden="true" />
                                <span className="min-w-0">
                                  <span className={`block truncate ${e.status === "paid" ? "text-zinc-500 line-through" : ""}`}>{e.title}</span>
                                  <span className="block text-xs text-zinc-500">{KIND[e.kind].label}{e.note ? ` · ${e.note}` : ""}</span>
                                </span>
                              </span>
                              <span className="shrink-0 text-right">
                                <span className="block font-semibold tabular-nums">{formatBRL(e.amount)}</span>
                                <StatusTag e={e} />
                              </span>
                            </Link>
                          </li>
                        ))}
                      </ul>
                    </section>
                  ))}
                </div>
              </>
            )}
          </Card>
        </div>
      )}
    </>
  );
}
