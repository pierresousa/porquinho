import type { ComponentType, SVGProps } from "react";

import {
  CalendarIcon,
  CardIcon,
  ChartBarIcon,
  ChatIcon,
  HelpIcon,
  CheckListIcon,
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
  /** Na barra inferior do celular; os demais ficam no menu "Mais". */
  mobile: boolean;
  /** Frase curta mostrada no menu "Mais". */
  hint?: string;
}

export const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", shortLabel: "Início", icon: HomeIcon, mobile: true },
  { href: "/transacoes", label: "Transações", shortLabel: "Extrato", icon: ListIcon, mobile: true },
  { href: "/relatorios", label: "Relatórios", shortLabel: "Relatórios", icon: ChartBarIcon, mobile: true },
  { href: "/planejamento", label: "Planejamento", shortLabel: "Planejar", icon: CalendarIcon, mobile: true },
  {
    href: "/calendario", label: "Vencimentos", shortLabel: "Vencimentos", icon: CalendarIcon, mobile: false,
    hint: "Contas, faturas, prestações e DARF do mês",
  },
  {
    href: "/cartoes", label: "Cartões", shortLabel: "Cartões", icon: CardIcon, mobile: false,
    hint: "Faturas, vencimentos e limite",
  },
  {
    href: "/perguntar", label: "Perguntar", shortLabel: "Perguntar", icon: ChatIcon, mobile: false,
    hint: "Pergunte sobre seus gastos em português",
  },
  {
    href: "/revisao", label: "Revisão do mês", shortLabel: "Revisão", icon: CheckListIcon, mobile: false,
    hint: "Pendências para deixar o mês em dia",
  },
  {
    href: "/investimentos", label: "Investimentos", shortLabel: "Investir", icon: TrendingIcon, mobile: false,
    hint: "Reserva, ações, FIIs e cripto",
  },
  {
    href: "/divisoes", label: "Divisões", shortLabel: "Divisões", icon: SplitIcon, mobile: false,
    hint: "Despesas divididas com amigos",
  },
  {
    href: "/importar", label: "Importar extrato", shortLabel: "Importar", icon: UploadIcon, mobile: false,
    hint: "Enviar extrato ou fatura",
  },
  {
    href: "/configuracoes", label: "Configurações", shortLabel: "Ajustes", icon: SlidersIcon, mobile: false,
    hint: "Contas, categorias, grupos e privacidade",
  },
  {
    href: "/ajuda", label: "Ajuda", shortLabel: "Ajuda", icon: HelpIcon, mobile: false,
    hint: "Como usar cada parte do Porquinho",
  },
];

export function isActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}
