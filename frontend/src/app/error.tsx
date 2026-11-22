"use client";

import { useEffect } from "react";

import { PiggyLogo } from "@/components/icons";
import { reportClientError } from "@/lib/api";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
    reportClientError(error);
  }, [error]);

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-4 px-6 text-center">
      <PiggyLogo className="h-12 w-12" />
      <h1 className="text-lg font-semibold">Algo deu errado nesta tela</h1>
      <p className="max-w-sm text-sm text-zinc-500">
        Seus dados estão seguros. Tente de novo — se continuar, recarregue a página.
        {error.digest ? ` (código ${error.digest})` : ""}
      </p>
      <button
        type="button"
        onClick={reset}
        className="rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
      >
        Tentar de novo
      </button>
    </main>
  );
}
