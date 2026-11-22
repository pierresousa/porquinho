"use client";

import { useEffect, useState } from "react";

import { useAuthProviders } from "@/lib/queries";

/**
 * Avisa quando o servidor está configurado com outro endereço do app: nesse caso os links
 * de "Esqueci minha senha" e o retorno do login com Google vão para o lugar errado.
 */
export function AppUrlCheck() {
  const providers = useAuthProviders();
  const [origin, setOrigin] = useState<string | null>(null);
  useEffect(() => setOrigin(window.location.origin), []);
  const configured = providers.data?.app_url;
  if (!configured || !origin || configured === origin || origin.includes("localhost")) return null;
  return (
    <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-3 text-sm text-amber-900">
      <p className="font-semibold">▲ Endereço do app configurado errado no servidor</p>
      <p className="mt-1">
        O servidor usa <code className="break-all">{configured}</code>, mas o app está aberto em{" "}
        <code className="break-all">{origin}</code>. Os links de recuperação de senha e o login com Google vão para o
        endereço errado.
      </p>
      <p className="mt-1">
        No Render → porquinho-api → Environment, defina <code>PUBLIC_APP_URL={origin}</code> (e use o mesmo valor em{" "}
        <code>CORS_ORIGINS</code>).
      </p>
    </div>
  );
}
