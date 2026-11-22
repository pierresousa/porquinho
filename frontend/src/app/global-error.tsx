"use client";

import { useEffect } from "react";

import { reportClientError } from "@/lib/api";

export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => reportClientError(error), [error]);
  return (
    <html lang="pt-BR">
      <body style={{ fontFamily: "system-ui, sans-serif", display: "grid", placeItems: "center", minHeight: "100vh", margin: 0 }}>
        <div style={{ textAlign: "center", padding: 24 }}>
          <p style={{ fontSize: 40, margin: 0 }} aria-hidden="true">
            🐷
          </p>
          <h1 style={{ fontSize: 18 }}>O Porquinho tropeçou</h1>
          <p style={{ color: "#71717a", fontSize: 14 }}>Recarregue a página. Seus dados estão seguros.</p>
          <button type="button" onClick={reset} style={{ padding: "10px 16px", borderRadius: 12, border: 0, background: "#d42a63", color: "#fff", fontWeight: 600 }}>
            Tentar de novo
          </button>
        </div>
      </body>
    </html>
  );
}
