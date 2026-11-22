import type { ComponentType, SVGProps } from "react";

import {
  CalculatorIcon,
  HomeIcon,
  ListIcon,
  SlidersIcon,
  TrendingIcon,
  UploadIcon,
} from "@/components/icons";

export interface NavItem {
  href: string;
  label: string;
  shortLabel: string;
  icon: ComponentType<SVGProps<SVGSVGElement>>;
  /** Aparece na barra inferior do celular. */
  mobile: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", shortLabel: "Início", icon: HomeIcon, mobile: true },
  { href: "/transacoes", label: "Transações", shortLabel: "Extrato", icon: ListIcon, mobile: true },
  { href: "/importar", label: "Importar extrato", shortLabel: "Importar", icon: UploadIcon, mobile: true },
  { href: "/simulador", label: "Simulador de compras", shortLabel: "Simular", icon: CalculatorIcon, mobile: true },
  { href: "/investimentos", label: "Investimentos", shortLabel: "Investir", icon: TrendingIcon, mobile: true },
  { href: "/configuracoes", label: "Configurações", shortLabel: "Ajustes", icon: SlidersIcon, mobile: false },
];

export function isActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}
