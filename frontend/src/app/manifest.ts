import type { MetadataRoute } from "next";

/** Ícones sem transparência (fundo rosa até a borda): cada celular recorta no formato dele.
 *  Torna o Porquinho instalável na tela inicial (Android/Chrome/Edge; iOS usa o apple-touch-icon). */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Porquinho Finance — finanças pessoais e da família",
    short_name: "Porquinho",
    description: "Gestão financeira pessoal, familiar e de investimentos.",
    lang: "pt-BR",
    start_url: "/dashboard",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    // Mesma cor do ícone: a tela de abertura fica rosa inteira, sem cantos pretos ou brancos.
    background_color: "#e8477f",
    theme_color: "#e8477f",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/maskable-192.png", sizes: "192x192", type: "image/png", purpose: "maskable" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
