"use client";

import { AppUrlCheck } from "@/components/auth/app-url-check";
import { LogoutIcon } from "@/components/icons";
import { AccountsCard } from "@/components/settings/accounts-card";
import { CategoriesCard } from "@/components/settings/categories-card";
import { CategorizationCard } from "@/components/settings/categorization-card";
import { GroupManageCard } from "@/components/settings/group-manage-card";
import { GroupsCard } from "@/components/settings/groups-card";
import { DataCard, PasswordCard } from "@/components/settings/security-data-card";
import { Card, PageHeader } from "@/components/ui";
import { useAuth, workspaceLabel } from "@/lib/auth-context";

export default function SettingsPage() {
  const { user, activeWorkspace, logout } = useAuth();

  return (
    <>
      <PageHeader
        title="Configurações"
        subtitle={activeWorkspace ? `Contexto ativo: ${workspaceLabel(activeWorkspace)}` : undefined}
      />

      <div className="mb-4 empty:hidden">
        <AppUrlCheck />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <GroupsCard />
        <GroupManageCard />
        <AccountsCard />
        <CategoriesCard />
        <CategorizationCard />
        <DataCard />
        <PasswordCard />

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

      </div>
    </>
  );
}
