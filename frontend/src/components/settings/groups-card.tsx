"use client";

import { useState, type FormEvent } from "react";

import { UserIcon, UsersIcon } from "@/components/icons";
import { Alert, Button, Card } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth, workspaceLabel } from "@/lib/auth-context";
import { createGroup } from "@/lib/queries";

const ROLE_LABEL = { owner: "Dono", admin: "Admin", member: "Membro" } as const;

/** Lista os contextos (pessoal + grupos), permite alternar e criar grupos. */
export function GroupsCard() {
  const { workspaces, activeWorkspace, setActiveWorkspace, reload } = useAuth();
  const [name, setName] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    setError(null);
    try {
      const group = await createGroup(name.trim());
      await reload();
      setActiveWorkspace(group.id);
      setName("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível criar o grupo.");
    } finally {
      setCreating(false);
    }
  }

  return (
    <Card>
      <h2 id="grupos" className="scroll-mt-24 text-base font-semibold">
        Pessoal e grupos
      </h2>
      <p className="mt-1 text-sm text-zinc-500">
        Cada grupo (ex.: Família) tem suas próprias contas, lançamentos, categorias e meta.
      </p>

      <ul className="mt-3 divide-y divide-zinc-100">
        {workspaces.map((w) => {
          const Icon = w.type === "group" ? UsersIcon : UserIcon;
          const active = w.id === activeWorkspace?.id;
          return (
            <li key={w.id} className="flex items-center gap-3 py-2.5">
              <Icon className="h-4 w-4 text-brand-600" />
              <span className="min-w-0 flex-1 truncate text-sm font-medium">{workspaceLabel(w)}</span>
              <span className="text-xs text-zinc-500">{ROLE_LABEL[w.role]}</span>
              {active ? (
                <span className="rounded-full bg-brand-50 px-2 py-0.5 text-xs font-semibold text-brand-700">Ativo</span>
              ) : (
                <button
                  type="button"
                  onClick={() => setActiveWorkspace(w.id)}
                  className="rounded-lg px-2 py-1 text-xs font-medium text-brand-600 hover:bg-brand-50"
                >
                  Usar
                </button>
              )}
            </li>
          );
        })}
      </ul>

      <form onSubmit={onCreate} className="mt-4 flex flex-col gap-2 sm:flex-row" noValidate>
        <label htmlFor="group-name" className="sr-only">
          Nome do novo grupo
        </label>
        <input
          id="group-name"
          placeholder="Nome do novo grupo (ex.: Família)"
          maxLength={120}
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="min-w-0 flex-1 rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-base shadow-sm outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 sm:text-sm"
        />
        <Button type="submit" loading={creating} disabled={!name.trim()}>
          Criar grupo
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
