"use client";

import Link from "next/link";

import { useImportReminders } from "@/lib/queries";

/** "Hora de importar": extratos e faturas que já devem estar disponíveis no banco. */
export function RemindersCard() {
  const { data } = useImportReminders();
  if (!data || data.length === 0) return null;
  return (
    <div className="mb-4 rounded-2xl border border-sky-200 bg-sky-50 px-5 py-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-sky-950">Hora de importar</p>
          <ul className="mt-1 space-y-0.5 text-sm text-sky-900/85">
            {data.map((r) => <li key={r.key}>{r.text}</li>)}
          </ul>
        </div>
        <Link href="/importar" className="shrink-0 rounded-xl bg-sky-700 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-800">
          Importar
        </Link>
      </div>
    </div>
  );
}
