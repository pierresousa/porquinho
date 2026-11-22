import type { NextConfig } from "next";

// URL do backend (Render em produção). Só o servidor do Next conhece esse endereço:
// o navegador sempre chama /api/* no próprio domínio do frontend, então o cookie
// de refresh é "first-party" (funciona no Safari/iOS, que bloqueia cookies de terceiros).
const apiUrl = (process.env.API_INTERNAL_URL ?? "http://localhost:8000").replace(/\/$/, "");

const nextConfig: NextConfig = {
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }];
  },
};

export default nextConfig;
