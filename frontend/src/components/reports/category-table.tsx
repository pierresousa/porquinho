"use client";

import { useState } from "react";

import { Card } from "@/components/ui";
import { formatBRL, formatMonthShort, formatPercent } from "@/lib/format";
import type { ReportCategoryRow } from "@/lib/types";

const COLLAPSED = 8;

/** Categorias do período: barra de participação + média mensal; detalhe mês a mês em tabela. */
export function CategoryTable({
  title,
  rows,
  months,
  color,
  emptyText,
}: {
  title: string;
  rows: ReportCategoryRow[];
  months: string[];
  color: string;
  emptyText: string;
}) {
  const [all, setAll] = useState(false);
  const visible = all ? rows : rows.slice(0, COLLAPSED);
  const max = Math.max(...rows.map((r) => Number(r.total)), 1);

  return (
    <Card>
      <h2 className="text-base font-semibold">{title}</h2>
      {rows.length === 0 ? (
        <p className="py-8 text-center text-sm text-zinc-500">{emptyText}</p>
      ) : (
        <>
          <ul className="mt-4 space-y-3">
            {visible.map((r) => {
              const name = r.category?.name ?? "Sem categoria";
              return (
                <li key={r.category?.id ?? "none"}>
                  <div className="flex items-baseline justify-between gap-3 text-sm">
                    <span className="min-w-0 truncate text-zinc-800">
                      <span aria-hidden="true" className="mr-1.5">
                        {r.category?.icon ?? "·"}
                      </span>
                      {name}
                    </span>
                    <span className="shrink-0 text-zinc-900">
                      <span className="font-medium">{formatBRL(r.total)}</span>
                      <span className="ml-2 text-xs text-zinc-500">{formatPercent(r.share)}</span>
                    </span>
                  </div>
                  <div className="mt-1 h-2 rounded-full bg-zinc-100">
                    <div
                      className="h-full rounded-full"
                      style={{ width: `${Math.max((Number(r.total) / max) * 100, 1.5)}%`, backgroundColor: color }}
                    />
                  </div>
                  {months.length > 1 && (
                    <p className="mt-0.5 text-xs text-zinc-500">
                      média de {formatBRL(r.monthly_average)}/mês · {r.count} lançamento(s)
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
          {rows.length > COLLAPSED && (
            <button type="button" onClick={() => setAll(!all)} className="mt-3 text-sm font-medium text-brand-600">
              {all ? "Mostrar menos" : `Ver todas (${rows.length})`}
            </button>
          )}
          {months.length > 1 && (
            <details className="mt-3 text-sm">
              <summary className="cursor-pointer text-xs font-medium text-zinc-500">Ver mês a mês</summary>
              <div className="relative mt-2 overflow-x-auto">
                <table className="w-full whitespace-nowrap text-xs">
                  <thead className="text-left text-zinc-500">
                    <tr>
                      <th className="sticky left-0 bg-white py-1 pr-3 font-medium">Categoria</th>
                      {months.map((m) => (
                        <th key={m} className="py-1 pr-3 text-right font-medium">
                          {formatMonthShort(m)}
                        </th>
                      ))}
                      <th className="py-1 text-right font-medium">Total</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {rows.map((r) => (
                      <tr key={r.category?.id ?? "none"}>
                        <td className="sticky left-0 bg-white py-1 pr-3">{r.category?.name ?? "Sem categoria"}</td>
                        {r.by_month.map((v, i) => (
                          <td key={months[i]} className={`py-1 pr-3 text-right ${Number(v) === 0 ? "text-zinc-300" : ""}`}>
                            {Number(v) === 0 ? "—" : formatBRL(v)}
                          </td>
                        ))}
                        <td className="py-1 text-right font-medium">{formatBRL(r.total)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
        </>
      )}
    </Card>
  );
}
