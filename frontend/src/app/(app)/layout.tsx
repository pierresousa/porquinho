"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { BottomNav, MobileTopBar } from "@/components/layout/mobile-nav";
import { Sidebar } from "@/components/layout/sidebar";
import { OpenFinanceAutoSync } from "@/components/openfinance/auto-sync";
import { TermsBanner } from "@/components/settings/privacy-cards";
import { QuickAdd } from "@/components/transactions/quick-add";
import { Splash } from "@/components/splash";
import { useAuth } from "@/lib/auth-context";

export default function AppLayout({ children }: { children: ReactNode }) {
  const { status, activeWorkspace } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "unauthenticated") router.replace("/login");
  }, [status, router]);

  if (status !== "authenticated") return <Splash />;

  return (
    <div className="min-h-dvh md:flex">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <MobileTopBar />
        {/* key: ao trocar de contexto (pessoal ↔ grupo) a página recarrega seus dados */}
        <main
          key={activeWorkspace?.id}
          className="mx-auto w-full max-w-6xl flex-1 px-4 pb-36 pt-5 md:px-8 md:pb-10 md:pt-8"
        >
          <TermsBanner />
          {children}
        </main>
      </div>
      <QuickAdd />
      <OpenFinanceAutoSync />
      <BottomNav />
    </div>
  );
}
