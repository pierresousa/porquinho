"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { PiggyLogo } from "@/components/icons";
import { Splash } from "@/components/splash";
import { useAuth } from "@/lib/auth-context";
import { safeNext } from "@/lib/next-url";

export default function AuthLayout({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "authenticated") router.replace(safeNext() ?? "/dashboard");
  }, [status, router]);

  if (status !== "unauthenticated") return <Splash />;

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center bg-gradient-to-b from-brand-50 to-zinc-50 px-4 py-10">
      <div className="mb-6 flex flex-col items-center gap-3 text-center">
        <PiggyLogo className="h-14 w-14" />
        <div>
          <p className="text-2xl font-semibold tracking-tight">Porquinho</p>
          <p className="text-sm text-zinc-500">Clareza hoje, planos para amanhã.</p>
        </div>
      </div>
      <div className="w-full max-w-sm rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
        {children}
      </div>
    </main>
  );
}
