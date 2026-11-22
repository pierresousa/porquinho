import Link from "next/link";

import { PiggyLogo } from "@/components/icons";

export default function NotFound() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-4 px-6 text-center">
      <PiggyLogo className="h-12 w-12" />
      <h1 className="text-lg font-semibold">Página não encontrada</h1>
      <p className="text-sm text-zinc-500">O endereço pode estar errado ou a página mudou de lugar.</p>
      <Link href="/dashboard" className="rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700">
        Ir para o início
      </Link>
    </main>
  );
}
