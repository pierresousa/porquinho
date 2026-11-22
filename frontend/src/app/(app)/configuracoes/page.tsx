"use client";

import { LogoutIcon, UserIcon, UsersIcon } from "@/components/icons";
import { AccountsCard } from "@/components/settings/accounts-card";
import { CategoriesCard } from "@/components/settings/categories-card";
import { CategorizationCard } from "@/components/settings/categorization-card";
import { Card, PageHeader } from "@/components/ui";
import { useAuth, workspaceLabel } from "@/lib/auth-context";

const ROLE_LABEL = { owner: "Dono", admin: "Admin", member: "Membro" } as const;

export default function SettingsPage() {
  const { user, workspaces, activeWorkspace, logout } = useAuth();

  return (
    <>
      <PageHeader
        title="Configurações"
        subtitle={activeWorkspace ? `Contas e categorias de: ${workspaceLabel(activeWorkspace)}` : undefined}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <AccountsCard />
        <CategoriesCard />
        <CategorizationCard />

        <Card>
          <h2 className="text-base font-semibold">Perfil</h2>
          <dl className="mt-3 space-y-2 text-sm">
            <div>
              <dt className="text-zinc-500">Nome</dt>
              <dd className="font-medium">{user?.name}</dd>
            </div>
            <div>
              <dt className="text-zinc-500">E-mail</dt>
              <dd className="font-medium">{user?.email}</dd>
            </div>
          </dl>
          <button
            type="button"
            onClick={logout}
            className="mt-5 inline-flex items-center gap-2 rounded-xl border border-zinc-200 px-3.5 py-2 text-sm font-medium text-zinc-700 transition hover:border-brand-300 hover:text-brand-700"
          >
            <LogoutIcon className="h-4 w-4" />
            Sair
          </button>
        </Card>

        <Card>
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Contextos</h2>
            <span className="text-xs text-zinc-500">Grupos chegam na Fase 6</span>
          </div>
          <ul className="mt-3 divide-y divide-zinc-100">
            {workspaces.map((w) => {
              const Icon = w.type === "group" ? UsersIcon : UserIcon;
              return (
                <li key={w.id} className="flex items-center gap-3 py-2.5">
                  <Icon className="h-4 w-4 text-brand-600" />
                  <span className="flex-1 text-sm font-medium">{workspaceLabel(w)}</span>
                  <span className="text-xs text-zinc-500">{ROLE_LABEL[w.role]}</span>
                </li>
              );
            })}
          </ul>
        </Card>
      </div>
    </>
  );
}
