"use client";

import { useState } from "react";

/** Pessoas sem conta que a parte representa (esposa, filho…). Cada uma conta na divisão. */
export function CompanionsInput({ value, onChange }: { value: string[]; onChange: (next: string[]) => void }) {
  const [draft, setDraft] = useState("");

  function add() {
    const name = draft.trim();
    if (!name || value.length >= 29) return;
    onChange([...value, name.slice(0, 80)]);
    setDraft("");
  }

  return (
    <div className="space-y-2 text-left">
      <p className="text-sm font-medium text-zinc-700">Vai mais alguém com você?</p>
      <p className="text-xs text-zinc-500">
        Acompanhantes sem conta (esposa, filhos…). Você paga e recebe por eles, mas cada um conta na divisão.
      </p>
      {value.length > 0 && (
        <ul className="flex flex-wrap gap-1.5">
          {value.map((name, i) => (
            <li key={`${name}-${i}`} className="flex items-center gap-1 rounded-full bg-brand-50 py-1 pl-3 pr-1 text-sm text-brand-800">
              {name}
              <button
                type="button"
                aria-label={`Remover ${name}`}
                onClick={() => onChange(value.filter((_, j) => j !== i))}
                className="rounded-full px-1.5 text-brand-500 hover:bg-brand-100 hover:text-brand-800"
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              add();
            }
          }}
          placeholder="Nome do acompanhante"
          aria-label="Nome do acompanhante"
          maxLength={80}
          className="min-w-0 flex-1 rounded-xl border border-zinc-300 bg-white px-3 py-2 text-base outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 sm:text-sm"
        />
        <button
          type="button"
          onClick={add}
          className="shrink-0 rounded-xl border border-zinc-200 px-3 py-2 text-sm font-medium text-zinc-700 hover:border-brand-300"
        >
          Adicionar
        </button>
      </div>
    </div>
  );
}
