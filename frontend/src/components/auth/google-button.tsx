"use client";

import { useEffect, useState } from "react";

import { useAuthProviders } from "@/lib/queries";
import { safeNext } from "@/lib/next-url";

/** Botão "Continuar com Google" — só aparece se o servidor tiver o login com Google configurado. */
export function GoogleButton({ label = "Continuar com Google" }: { label?: string }) {
  const providers = useAuthProviders();
  const [next, setNext] = useState("/dashboard");
  useEffect(() => setNext(safeNext() ?? "/dashboard"), []);
  if (!providers.data?.google) return null;

  return (
    <>
      <a
        href={`/api/v1/auth/google/start?next=${encodeURIComponent(next)}`}
        className="flex w-full items-center justify-center gap-2 rounded-xl border border-zinc-300 bg-white px-4 py-2.5 text-sm font-semibold text-zinc-800 shadow-sm transition hover:border-zinc-400 hover:bg-zinc-50"
      >
        <span aria-hidden="true" className="flex h-5 w-5 items-center justify-center rounded-full border border-zinc-300 text-[11px] font-bold">
          G
        </span>
        {label}
      </a>
      <div className="flex items-center gap-3 text-xs text-zinc-400" aria-hidden="true">
        <span className="h-px flex-1 bg-zinc-200" />
        ou
        <span className="h-px flex-1 bg-zinc-200" />
      </div>
    </>
  );
}

const GOOGLE_ERRORS: Record<string, string> = {
  google: "Não foi possível entrar com o Google. Tente de novo.",
  "google-cancelado": "Login com o Google cancelado.",
  "google-desativado": "O login com Google ainda não está ativado neste servidor.",
};

export function useLoginErrorFromUrl(): string | null {
  const [message, setMessage] = useState<string | null>(null);
  useEffect(() => {
    const code = new URLSearchParams(window.location.search).get("erro");
    if (code && GOOGLE_ERRORS[code]) setMessage(GOOGLE_ERRORS[code]);
  }, []);
  return message;
}
