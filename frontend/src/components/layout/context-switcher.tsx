"use client";

import { useRouter } from "next/navigation";

import { ChevronDownIcon, UserIcon, UsersIcon } from "@/components/icons";
import { useAuth, workspaceLabel } from "@/lib/auth-context";

const NEW_GROUP = "__new_group__";

/** Alterna entre o espaço pessoal e os grupos (ex.: "Família"). */
export function ContextSwitcher({ className = "" }: { className?: string }) {
  const { workspaces, activeWorkspace, setActiveWorkspace } = useAuth();
  const router = useRouter();
  const LeadingIcon = activeWorkspace?.type === "group" ? UsersIcon : UserIcon;

  return (
    <label className={`relative block ${className}`}>
      <span className="sr-only">Contexto financeiro</span>
      <LeadingIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-brand-600" />
      <select
        value={activeWorkspace?.id ?? ""}
        onChange={(e) => {
          if (e.target.value === NEW_GROUP) {
            router.push("/configuracoes#grupos");
            return;
          }
          setActiveWorkspace(e.target.value);
        }}
        className="w-full cursor-pointer appearance-none rounded-xl border border-zinc-200 bg-white py-2 pl-9 pr-8 text-sm font-medium text-zinc-800 shadow-sm outline-none transition hover:border-brand-300 focus-visible:border-brand-400 focus-visible:ring-2 focus-visible:ring-brand-200"
      >
        {workspaces.map((w) => (
          <option key={w.id} value={w.id}>
            {workspaceLabel(w)}
          </option>
        ))}
        <option value={NEW_GROUP}>＋ Novo grupo…</option>
      </select>
      <ChevronDownIcon className="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
    </label>
  );
}
