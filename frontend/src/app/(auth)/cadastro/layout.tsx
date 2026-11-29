import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Criar conta grátis",
  description: "Crie sua conta grátis no Porquinho Finance e transforme o extrato do banco em um plano para o mês.",
  alternates: { canonical: "/cadastro" },
};

export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
