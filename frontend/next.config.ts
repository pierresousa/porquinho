import type { NextConfig } from "next";

// URL do backend (Render em produção). Só o servidor do Next conhece esse endereço:
// o navegador sempre chama /api/* no próprio domínio do frontend, então o cookie
// de refresh é "first-party" (funciona no Safari/iOS, que bloqueia cookies de terceiros).
const apiUrl = (process.env.API_INTERNAL_URL ?? "http://localhost:8000").replace(/\/$/, "");
const isProd = process.env.NODE_ENV === "production";

// Tudo é servido do próprio domínio (a API passa pelo rewrite abaixo).
const csp = [
  "default-src 'self'",
  // Pluggy: widget oficial do Open Finance (script do CDN deles + janela própria).
  `script-src 'self' 'unsafe-inline' https://cdn.pluggy.ai${isProd ? "" : " 'unsafe-eval'"}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https://*.pluggy.ai",
  "font-src 'self' data:",
  "connect-src 'self' https://*.pluggy.ai",
  "frame-src https://*.pluggy.ai",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
  ...(isProd ? [{ key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" }] : []),
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }];
  },
  async headers() {
    // Telas com login e links pessoais (convites, redefinir senha) ficam fora dos buscadores.
    const privatePaths = [
      "dashboard", "transacoes", "relatorios", "planejamento", "investimentos", "divisoes", "importar",
      "configuracoes", "fechamento", "revisao", "calendario", "cartoes", "simulador", "convite", "divisao", "perguntar",
      "esqueci-senha", "redefinir-senha", "api",
    ];
    const noindex = [{ key: "X-Robots-Tag", value: "noindex, nofollow" }];
    return [
      { source: "/:path*", headers: securityHeaders },
      ...privatePaths.flatMap((p) => [
        { source: `/${p}`, headers: noindex },
        { source: `/${p}/:path*`, headers: noindex },
      ]),
    ];
  },
};

export default nextConfig;
