import type { ComponentType, SVGProps } from "react";

import {
  CalendarIcon,
  ChartBarIcon,
  HomeIcon,
  ListIcon,
  SlidersIcon,
  SplitIcon,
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
  { href: "/relatorios", label: "Relatórios", shortLabel: "Relatórios", icon: ChartBarIcon, mobile: false },
  { href: "/planejamento", label: "Planejamento", shortLabel: "Planejar", icon: CalendarIcon, mobile: true },
  { href: "/divisoes", label: "Divisões", shortLabel: "Divisões", icon: SplitIcon, mobile: true },
  { href: "/importar", label: "Importar extrato", shortLabel: "Importar", icon: UploadIcon, mobile: false },
  { href: "/investimentos", label: "Investimentos", shortLabel: "Investir", icon: TrendingIcon, mobile: true },
  { href: "/configuracoes", label: "Configurações", shortLabel: "Ajustes", icon: SlidersIcon, mobile: false },
];

export function isActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}
