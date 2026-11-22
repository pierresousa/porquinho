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

export type ImportItemStatus = "new" | "duplicate" | "possible_duplicate";

export interface ImportItem {
  dedup_hash: string;
  date: string;
  description: string;
  amount: string;
  kind: TransactionKind;
  category_id: string | null;
  installment_no: number | null;
  installment_total: number | null;
  external_id: string | null;
  notes: string | null;
  suggested_category_id: string | null;
  suggestion_source: string | null;
}

export interface ImportPreviewItem extends ImportItem {
  status: ImportItemStatus;
}

export interface ImportPreview {
  account_id: string;
  institution: string;
  statement_kind: "checking" | "credit_card";
  file_format: "csv" | "ofx" | "pdf";
  file_sha256: string;
  period_start: string | null;
  period_end: string | null;
  warnings: string[];
  counts: { total: number; new: number; duplicate: number; possible_duplicate: number };
  items: ImportPreviewItem[];
}

export interface ImportBatch {
  id: string;
  account: Ref;
  institution: string;
  file_format: string;
  statement_kind: string;
  period_start: string | null;
  period_end: string | null;
  rows_total: number;
  rows_imported: number;
  rows_skipped: number;
  created_by: Ref | null;
  created_at: string;
  reverted_at: string | null;
}

export interface CategorySuggestion {
  category_id: string | null;
  source: "rule_exact" | "rule_contains" | "similarity" | "keyword" | null;
  confidence: number | null;
}

export interface CategorizationRule {
  id: string;
  match_type: "exact" | "contains";
  category_kind: CategoryKind;
  pattern: string;
  category: Ref & { icon: string | null; color: string | null };
  confirmations: number;
  corrections: number;
  hits: number;
  confidence: number;
  last_used_at: string | null;
}

export interface CategorizationStats {
  rules: number;
  confirmed: number;
  corrected: number;
  learned: number;
  accuracy: number | null;
  uncategorized: number;
  days: number;
}

export type GoalStatus = "no_goal" | "no_income" | "on_track" | "at_risk" | "over";

export interface Dashboard {
  date_from: string;
  date_to: string;
  income: string;
  expense: string;
  net: string;
  transactions: number;
  goal: {
    pct: string | null;
    status: GoalStatus;
    savings_rate: string | null;
    spending_limit: string | null;
    remaining: string | null;
    used_pct: string | null;
    income_basis: "actual" | "promised";
    expected_income: string | null;
  };
  by_category: {
    category: (Ref & { icon: string | null; color: string | null }) | null;
    amount: string;
    share: string;
    count: number;
  }[];
  monthly: { month: string; income: string; expense: string; net: string; savings_rate: string | null }[];
  daily: { date: string; expense: string; cumulative: string }[];
}

export interface Member {
  user_id: string;
  name: string;
  email: string;
  role: MemberRole;
  joined_at: string;
  is_me: boolean;
}

export interface Invite {
  id: string;
  email: string | null;
  role: "admin" | "member";
  invited_by: string | null;
  created_at: string;
  expires_at: string;
}

export interface InviteCreated extends Invite {
  token: string;
}

export interface InvitePublic {
  workspace_name: string;
  invited_by: string | null;
  expires_at: string;
  status: "valid" | "expired" | "used" | "revoked";
  restricted_to_email: boolean;
}

export interface SalaryPromise {
  id: string;
  description: string;
  amount: string;
  day_of_month: number;
  category: (Ref & { icon: string | null; color: string | null }) | null;
  start_month: string;
  end_month: string | null;
  is_active: boolean;
}

export interface SalaryPromiseInput {
  description: string;
  amount: string;
  day_of_month: number;
  category_id: string | null;
  start_month: string | null;
  end_month: string | null;
}

export interface SimulationInput {
  description: string;
  total_amount: string;
  mode: "cash" | "installments";
  installments: number;
  monthly_interest_pct: string;
  first_due_month: string | null;
  current_balance: string;
  horizon_months: number;
}

export interface SimulationMonth {
  month: string;
  income: string;
  baseline_expense: string;
  committed: string;
  purchase: string;
  free: string;
  savings_rate: string | null;
  meets_goal: boolean | null;
  balance: string | null;
}

export interface Simulation {
  description: string;
  mode: "cash" | "installments";
  total_amount: string;
  installments: number;
  installment_value: string;
  total_paid: string;
  interest_paid: string;
  baseline: {
    average_expense: string;
    months_used: number;
    promised_income_now: string;
    committed_next_month: string;
    goal_pct: string | null;
  };
  months: SimulationMonth[];
  verdict: "comfortable" | "tight" | "risky" | "no_income";
  verdict_text: string;
  months_below_goal: number;
  months_negative: number;
  min_free: string;
  first_negative_month: string | null;
  balance_after_purchase: string | null;
}

export interface ReserveMovement {
  id: string;
  date: string;
  amount: string;
  note: string | null;
  created_by: string | null;
}

export interface Reserve {
  target_months: number;
  target_amount_override: string | null;
  monthly_expense: string;
  expense_months_used: number;
  target_amount: string | null;
  balance: string;
  progress: string | null;
  months_covered: string | null;
  remaining: string | null;
  status: "no_target" | "building" | "reached";
  movements: ReserveMovement[];
  history: { month: string; balance: string }[];
}

export interface CryptoChain {
  key: string;
  name: string;
  native_symbol: string;
  available: boolean;
  note: string | null;
}

export interface CryptoWallet {
  id: string;
  chain: string;
  chain_name: string;
  address: string;
  label: string | null;
  explorer_url: string;
  last_synced_at: string | null;
  last_sync_error: string | null;
  balances: { asset: string; quantity: string; value_brl: string | null; priced: boolean }[];
  value_brl: string | null;
  reported_native_balance: string | null;
  native_mismatch: boolean;
}

export interface CryptoAsset {
  asset: string;
  price_symbol: string | null;
  quantity: string;
  average_cost_usd: string | null;
  average_cost_brl: string | null;
  cost_basis_brl: string | null;
  price_usd: string | null;
  price_brl: string | null;
  value_brl: string | null;
  pnl_brl: string | null;
  pnl_pct: string | null;
  cost_complete: boolean;
}

export interface CryptoPortfolio {
  assets: CryptoAsset[];
  other_tokens: number;
  wallets: CryptoWallet[];
  value_brl: string;
  cost_brl: string;
  pnl_brl: string;
  prices_available: boolean;
}

export interface SyncResult {
  ok: boolean;
  new_movements: number;
  error: string | null;
}

export interface BtcAnalysis {
  currency: "USD" | "BRL";
  range: string;
  as_of: string;
  price: number;
  change_1d: number | null;
  ath: number;
  ath_date: string;
  drawdown: number | null;
  sma50: number | null;
  sma200: number | null;
  wma200: number | null;
  mayer: number | null;
  pi_ratio: number | null;
  phase: {
    key: "alta" | "distribuicao" | "baixa" | "acumulacao";
    label: string;
    description: string;
    months_since_halving: number;
    last_halving: string;
    next_halving_estimate: string;
    days_to_next_halving: number;
  };
  zone: { key: "compra_forte" | "compra" | "neutra" | "atencao" | "venda"; label: string; reasons: string[] };
  levels: { buy_mayer: number | null; sell_mayer: number | null; wma200: number | null };
  points: { date: string; close: number; sma50: number | null; sma200: number | null; wma200: number | null }[];
  markers: { date: string; kind: "buy" | "sell" | "high" | "low" | "halving" | "pi_top"; label: string }[];
  disclaimer: string;
  source: string;
}
