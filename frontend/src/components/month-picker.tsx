"use client";

import { addMonths, formatMonth } from "@/lib/format";

export function MonthPicker({ month, onChange }: { month: Date; onChange: (month: Date) => void }) {
  return (
    <div className="flex items-center justify-between gap-2 rounded-2xl border border-zinc-200 bg-white p-1.5 shadow-sm sm:w-80">
      <button
        type="button"
        onClick={() => onChange(addMonths(month, -1))}
        aria-label="Mês anterior"
        className="rounded-xl px-3 py-1.5 text-lg text-zinc-500 transition hover:bg-zinc-100"
      >
        ‹
      </button>
      <span className="text-sm font-semibold">{formatMonth(month)}</span>
      <button
        type="button"
        onClick={() => onChange(addMonths(month, 1))}
        aria-label="Próximo mês"
        className="rounded-xl px-3 py-1.5 text-lg text-zinc-500 transition hover:bg-zinc-100"
      >
        ›
      </button>
    </div>
  );
}
