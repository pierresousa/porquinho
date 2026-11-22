"use client";

import { useEffect, useState } from "react";

import { PiggyLogo } from "@/components/icons";

/** Tela de carregamento. Avisa quando o servidor gratuito está "acordando". */
export function Splash() {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), 4000);
    return () => clearTimeout(timer);
  }, []);

  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-4 px-6 text-center">
      <PiggyLogo className="h-12 w-12 animate-pulse" />
      <p className="text-sm text-zinc-500">
        {slow
          ? "Acordando o servidor… no plano gratuito isso pode levar até um minuto."
          : "Carregando…"}
      </p>
    </div>
  );
}
