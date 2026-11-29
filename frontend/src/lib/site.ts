/** Endereço público e textos usados em SEO (metadados, sitemap, robots, imagem de compartilhamento). */
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? "https://porquinho-finance.vercel.app").replace(/\/$/, "");
export const SITE_NAME = "Porquinho Finance";
export const SITE_TAGLINE = "Seu extrato vira um plano";
export const SITE_DESCRIPTION =
  "Controle financeiro pessoal e da família a partir do extrato do banco e da fatura do cartão. Categorias " +
  "automáticas, metas de economia, simulador de compras parceladas, ações, FIIs e criptomoedas — grátis e " +
  "sem pedir a senha do banco.";

/** Áreas que exigem login ou são links pessoais: fora dos buscadores. */
export const PRIVATE_PATHS = [
  "/dashboard", "/transacoes", "/relatorios", "/planejamento", "/investimentos", "/divisoes", "/importar",
  "/configuracoes", "/fechamento", "/revisao", "/calendario", "/cartoes", "/simulador", "/convite",
  "/divisao", "/perguntar", "/esqueci-senha", "/redefinir-senha", "/api",
];
