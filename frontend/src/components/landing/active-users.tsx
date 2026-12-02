"use client";

import { useEffect, useState } from "react";

/**
 * "N pessoas organizaram as finanças…". Vem pronto da página (quando a API respondeu na hora em que
 * ela foi gerada) e é conferido de novo no navegador — assim um deploy com a API ainda subindo não
 * deixa a página sem o número por uma hora. De quebra, já acorda a API antes de a pessoa entrar.
 */
export function ActiveUsers({ initial }: { initial: number | null }) {
  const [count, setCount] = useState(initial);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/public/stats", { signal: controller.signal })
      .then((r) => (r.ok ? r.json() : null))
      .then((data: { active_users?: number } | null) => {
        if (typeof data?.active_users === "number") setCount(data.active_users);
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, []);

  if (count === null || count <= 0) return null;
  return (
    <p className="mt-5 flex items-center gap-2 text-sm text-plum/75">
      <span className="relative flex h-2.5 w-2.5" aria-hidden="true">
        <span className="absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-60 motion-safe:animate-ping" />
        <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-500" />
      </span>
      <span>
        <strong className="font-semibold text-plum">
          {count.toLocaleString("pt-BR")} {count === 1 ? "pessoa organizou" : "pessoas organizaram"}
        </strong>{" "}
        as finanças com o Porquinho nos últimos 30 dias.
      </span>
    </p>
  );
}
