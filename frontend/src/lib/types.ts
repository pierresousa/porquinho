// Tipos espelhando os schemas da API. Na Fase 2 passam a ser gerados do OpenAPI
// (openapi-typescript) para nunca divergirem do backend.

export type WorkspaceType = "personal" | "group";
export type MemberRole = "owner" | "admin" | "member";

export interface User {
  id: string;
  name: string;
  email: string;
}

export interface Workspace {
  id: string;
  name: string;
  type: WorkspaceType;
  role: MemberRole;
  currency: string;
  savings_goal_pct: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface Me {
  user: User;
  workspaces: Workspace[];
}

export type AccountType = "checking" | "credit_card" | "cash";
export type Institution = "nubank" | "itau" | "other";

export interface Account {
  id: string;
  name: string;
  type: AccountType;
  institution: Institution;
  archived_at: string | null;
}

export type CategoryKind = "income" | "expense";

export interface Category {
  id: string;
  kind: CategoryKind;
  name: string;
  icon: string | null;
  color: string | null;
  is_system: boolean;
}

export type TransactionKind = "income" | "expense" | "refund" | "transfer" | "card_payment";

export interface Ref {
  id: string;
  name: string;
}

export interface Transaction {
  id: string;
  date: string; // YYYY-MM-DD
  description: string;
  amount: string; // decimal com sinal, ex.: "-12.55"
  kind: TransactionKind;
  account: Ref;
  category: (Ref & { icon: string | null; color: string | null }) | null;
  notes: string | null;
  installment_no: number | null;
  installment_total: number | null;
  categorization_source: string;
  created_by: Ref | null;
  created_at: string;
}

export interface Totals {
  income: string;
  expense: string;
  net: string;
}

export interface TransactionPage {
  items: Transaction[];
  total: number;
  totals: Totals;
}

export interface TransactionInput {
  account_id: string;
  date: string;
  description: string;
  amount: string;
  kind: TransactionKind;
  category_id: string | null;
  notes: string | null;
  installment_no: number | null;
  installment_total: number | null;
}

export interface TransactionFilters {
  date_from?: string;
  date_to?: string;
  account_id?: string;
  category_id?: string;
  kind?: TransactionKind;
  q?: string;
  uncategorized?: boolean;
  limit?: number;
  offset?: number;
}
