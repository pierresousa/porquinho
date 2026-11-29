import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Entrar",
  description: "Entre no Porquinho Finance para ver suas contas, metas e investimentos.",
  alternates: { canonical: "/login" },
};

export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
