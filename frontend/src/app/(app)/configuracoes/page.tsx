"use client";

import { AppUrlCheck } from "@/components/auth/app-url-check";
import { AccountsCard } from "@/components/settings/accounts-card";
import { CategoriesCard } from "@/components/settings/categories-card";
import { CategorizationCard } from "@/components/settings/categorization-card";
import { GroupManageCard } from "@/components/settings/group-manage-card";
import { GroupsCard } from "@/components/settings/groups-card";
import { PrivacyCard, ProfileCard, SessionsCard } from "@/components/settings/privacy-cards";
import { PushCard } from "@/components/settings/push-card";
import { DataCard, PasswordCard } from "@/components/settings/security-data-card";
import { PageHeader } from "@/components/ui";
import { useAuth, workspaceLabel } from "@/lib/auth-context";

export default function SettingsPage() {
  const { activeWorkspace } = useAuth();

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

        <ProfileCard />
        <PushCard />
        <SessionsCard />
        <PrivacyCard />

      </div>
    </>
  );
}
