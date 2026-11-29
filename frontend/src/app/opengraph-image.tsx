import { ImageResponse } from "next/og";

import { SITE_NAME, SITE_TAGLINE } from "@/lib/site";

export const alt = `${SITE_NAME}: ${SITE_TAGLINE}`;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

/** Imagem que aparece ao compartilhar o link (WhatsApp, redes, buscadores). */
export default function OpengraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between",
          background: "#fff8fa", padding: "72px 80px", color: "#2b0f1e",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
          <svg width="96" height="96" viewBox="0 0 32 32">
            <rect width="32" height="32" rx="9" fill="#e8477f" />
            <path d="M10.6 12.4 9.6 7.8l4.6 2.9z" fill="#fbcfe0" />
            <ellipse cx="15.5" cy="17" rx="9" ry="6.8" fill="#fce7ef" />
            <rect x="12.5" y="10.6" width="5" height="1.3" rx="0.65" fill="#e8477f" />
            <ellipse cx="24.2" cy="17.4" rx="2.4" ry="2" fill="#fbcfe0" />
            <circle cx="23.6" cy="17.4" r="0.45" fill="#b11d4e" />
            <circle cx="24.8" cy="17.4" r="0.45" fill="#b11d4e" />
            <circle cx="20.3" cy="14.8" r="0.9" fill="#7a1b3b" />
            <rect x="10.5" y="21.5" width="2.6" height="4" rx="1" fill="#fce7ef" />
            <rect x="17.5" y="21.5" width="2.6" height="4" rx="1" fill="#fce7ef" />
          </svg>
          <span style={{ fontSize: 44, fontWeight: 700 }}>{SITE_NAME}</span>
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <span style={{ fontSize: 96, fontWeight: 800, letterSpacing: -3, lineHeight: 1 }}>{SITE_TAGLINE}.</span>
          <span style={{ fontSize: 34, marginTop: 28, color: "#6b3a52" }}>
            Extrato do banco e do cartão organizado, metas do mês e investimentos. Grátis.
          </span>
        </div>
      </div>
    ),
    size,
  );
}
