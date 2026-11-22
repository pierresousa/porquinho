"use client";

import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Segmented } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useArchiveCategory, useCategories, useCreateCategory } from "@/lib/queries";
import type { CategoryKind } from "@/lib/types";

export function CategoriesCard() {
  const categories = useCategories();
  const create = useCreateCategory();
  const archive = useArchiveCategory();

  const [kind, setKind] = useState<CategoryKind>("expense");
  const [name, setName] = useState("");
  const [icon, setIcon] = useState("");
  const [error, setError] = useState<string | null>(null);

  const list = (categories.data ?? []).filter((c) => c.kind === kind);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (!name.trim()) {
      setError("Dê um nome para a categoria.");
      return;
    }
    try {
      await create.mutateAsync({ kind, name: name.trim(), icon: icon.trim() || null });
      setName("");
      setIcon("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível criar a categoria.");
    }
  }

  return (
    <Card>
      <h2 id="categorias" className="scroll-mt-24 text-base font-semibold">
        Categorias
      </h2>
      <p className="mt-1 text-sm text-zinc-500">
        As categorias padrão valem para todos; as suas ficam só neste contexto.
      </p>

      <div className="mt-3">
        <Segmented<CategoryKind>
          label="Tipo de categoria"
          value={kind}
          onChange={setKind}
          options={[
            { value: "expense", label: "Despesas" },
            { value: "income", label: "Ganhos" },
          ]}
        />
      </div>

      <ul className="mt-3 flex flex-wrap gap-2">
        {list.map((c) => (
          <li
            key={c.id}
            className="inline-flex items-center gap-1.5 rounded-full border border-zinc-200 bg-white py-1 pl-2.5 pr-1.5 text-sm"
          >
            {c.icon && <span aria-hidden="true">{c.icon}</span>}
            <span>{c.name}</span>
            {c.is_system ? (
              <span className="pr-1 text-[10px] uppercase tracking-wide text-zinc-400">padrão</span>
            ) : (
              <button
                type="button"
                onClick={() => archive.mutate(c.id)}
                aria-label={`Arquivar ${c.name}`}
                className="rounded-full px-1.5 text-zinc-400 transition hover:bg-red-50 hover:text-red-600"
              >
                ×
              </button>
            )}
          </li>
        ))}
      </ul>

      <form onSubmit={onSubmit} className="mt-4 flex flex-col gap-2 sm:flex-row" noValidate>
        <label className="sr-only" htmlFor="category-icon">
          Emoji
        </label>
        <input
          id="category-icon"
          placeholder="😀"
          maxLength={4}
          value={icon}
          onChange={(e) => setIcon(e.target.value)}
          className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2.5 text-center text-base shadow-sm outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 sm:w-16"
        />
        <label className="sr-only" htmlFor="category-name">
          Nome da categoria
        </label>
        <input
          id="category-name"
          placeholder={kind === "expense" ? "Nova categoria de despesa" : "Nova categoria de ganho"}
          maxLength={60}
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="min-w-0 flex-1 rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-base shadow-sm outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 sm:text-sm"
        />
        <Button type="submit" loading={create.isPending}>
          Adicionar
        </Button>
      </form>
      {error && (
        <div className="mt-2">
          <Alert>{error}</Alert>
        </div>
      )}
    </Card>
  );
}
