// Tipos espelhando os schemas da API. Na Fase 2 passam a ser gerados do OpenAPI
// (openapi-typescript) para nunca divergirem do backend.

export type WorkspaceType = "personal" | "group";
export type MemberRole = "owner" | "admin" | "member";

export interface User {
  id: string;
  name: string;
  email: string;
  has_password?: boolean;
  needs_terms?: boolean;
  notify_email?: boolean;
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

export type AccountType = "checking" | "credit_card" | "cash" | "envelope";
export type Institution =
  | "nubank" | "itau" | "inter" | "bradesco" | "bb" | "santander" | "c6" | "sicoob" | "caixa" | "other";

export interface Account {
  id: string;
  name: string;
  type: AccountType;
  institution: Institution;
  owner?: { id: string; name: string } | null;
  card_limit?: string | null;
  card_due_day?: number | null;
  archived_at: string | null;
  /** Mora em outro espaço e aparece aqui (ex.: conta sua do grupo, vista no Pessoal). */
  home?: { id: string; name: string } | null;
  /** Grupos onde a conta também aparece. */
  shared_in?: { id: string; name: string }[];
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

export type TransactionKind = "income" | "expense" | "refund" | "transfer" | "card_payment" | "fund" | "investment";
export type InvestmentAction = "application" | "redemption" | "rebalance";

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
  investment_action?: InvestmentAction | null;
  account: Ref;
  category: (Ref & { icon: string | null; color: string | null }) | null;
  notes: string | null;
  installment_no: number | null;
  installment_total: number | null;
  categorization_source: string;
  created_by: Ref | null;
  created_at: string;
  tags?: string[];
  split_parent_id?: string | null;
  envelope?: Ref | null;
  envelope_locked?: boolean;
  envelope_move?: boolean;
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
  investment_action?: InvestmentAction | null;
  category_id: string | null;
  notes: string | null;
  installment_no: number | null;
  installment_total: number | null;
  tags?: string[];
}

export interface TransactionFilters {
  date_from?: string;
  date_to?: string;
  account_id?: string;
  category_id?: string;
  kind?: TransactionKind;
  q?: string;
  uncategorized?: boolean;
  tag?: string;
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
  balance_date?: string | null;
  balance_amount?: string | null;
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
  kind: "opening" | "deposit" | "withdraw" | "yield";
  note: string | null;
  created_by: string | null;
  transaction: { id: string; date: string; description: string; amount: string; account: string } | null;
  snapshot_balance: string | null;
  included_in: string | null;
  holder_id: string | null;
  holder_name: string | null;
  mine: boolean;
  goal_id?: string | null;
  goal_name?: string | null;
}

export interface ReserveHolder {
  user_id: string | null;
  name: string;
  is_me: boolean;
  balance: string;
  share: string | null;
  saved: string;
  yield_total: string;
  last_update: string | null;
}

export interface ReserveCandidate {
  id: string;
  date: string;
  description: string;
  amount: string;
  kind: string;
  account: string;
  suggested: boolean;
  direction: "deposit" | "withdraw";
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
  total_deposited: string;
  total_yield: string;
  holders: ReserveHolder[];
  earmarked: string;
  free_balance: string;
  goals: { id: string; name: string; icon: string | null; amount: string }[];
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
  balances: { asset: string; quantity: string; value_brl: string | null; value_usd: string | null; priced: boolean }[];
  value_brl: string | null;
  value_usd: string | null;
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
  cost_basis_usd: string | null;
  value_usd: string | null;
  pnl_usd: string | null;
  pnl_pct_usd: string | null;
}

export interface CryptoPeriodAsset {
  asset: string;
  buys: number;
  bought_quantity: string;
  bought_brl: string | null;
  bought_usd: string | null;
  average_brl: string | null;
  average_usd: string | null;
  sold_quantity: string;
  sold_brl: string | null;
  sold_usd: string | null;
  complete: boolean;
  sold_average_brl?: string | null;
  sold_average_usd?: string | null;
  /** Por unidade: preço de venda/enviado − preço médio de compra. */
  difference_brl?: string | null;
  difference_usd?: string | null;
  difference_pct?: string | null;
  /** Quanto o que saiu tinha custado (preço médio × quantidade) e o lucro (valor vendido − custo). */
  sold_cost_brl?: string | null;
  sold_cost_usd?: string | null;
  profit_brl?: string | null;
  profit_usd?: string | null;
}

export interface CryptoWarning {
  kind: "lookalike_address" | "fake_token";
  chain: string;
  tx_hash: string;
  date: string;
  asset: string;
  counterparty: string | null;
  resembles: string | null;
  message: string;
}

export interface CryptoPortfolio {
  cached_at?: string | null;
  realized?: CryptoRealized[];
  assets: CryptoAsset[];
  other_tokens: number;
  wallets: CryptoWallet[];
  value_brl: string;
  cost_brl: string;
  pnl_brl: string;
  value_usd: string;
  cost_usd: string;
  pnl_usd: string;
  prices_available: boolean;
  period: { date_from: string; date_to: string; assets: CryptoPeriodAsset[] } | null;
  saved_periods: CryptoSavedPeriod[];
  warnings: CryptoWarning[];
  tax_months: CryptoTaxMonth[];
}

export interface CryptoTaxMonth {
  month: string;
  operations: number;
  sales: string;
  gain: string;
  loss?: string;
  exempt: boolean;
  tax: string;
  due_date: string | null;
  incomplete: boolean;
}

export interface CryptoSale {
  movement_id: string;
  date: string;
  asset: string;
  quantity: string;
  proceeds: string | null;
  cost: string | null;
  gain: string | null;
  counterparty: string | null;
  informed?: boolean;
  sale_price_brl?: string | null;
  cost_price_brl?: string | null;
}

/** Vendas de um ativo: preço médio de venda × custo médio, e o lucro realizado. */
export interface CryptoRealized {
  asset: string;
  sales: number;
  quantity: string;
  average_sale_brl: string | null;
  average_cost_brl: string | null;
  proceeds_brl: string | null;
  cost_brl: string | null;
  gain_brl: string | null;
  gain_pct: string | null;
  complete: boolean;
  last_sale: string;
}

export interface AddressResult {
  address: string;
  checks: { chain: string; name: string; status: "found" | "empty" | "already" | "unavailable" | "error"; error: string | null }[];
  added: string[];
  sync_errors: Record<string, string>;
  new_movements: number;
}

export interface SyncResult {
  ok: boolean;
  new_movements: number;
  error: string | null;
}

export interface BtcAnalysis {
  live?: boolean;
  updated_at?: string | null;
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

// ------------------------------------------------------------- Fase 12

export type CatRef = (Ref & { icon: string | null; color: string | null }) | null;

export interface ReportMonth {
  month: string;
  income: string;
  expense: string;
  net: string;
  savings_rate: string | null;
}

export interface ReportCategoryRow {
  category: CatRef;
  total: string;
  share: string;
  monthly_average: string;
  by_month: string[];
  count: number;
}

export interface Report {
  date_from: string;
  date_to: string;
  months: ReportMonth[];
  income: string;
  expense: string;
  net: string;
  savings_rate: string | null;
  monthly_income_avg: string;
  monthly_expense_avg: string;
  transactions: number;
  best_month: string | null;
  worst_month: string | null;
  expense_by_category: ReportCategoryRow[];
  income_by_category: ReportCategoryRow[];
  top_merchants: { name: string; total: string; count: number }[];
  top_expenses: { date: string; description: string; amount: string; category: CatRef }[];
  previous: { date_from: string; date_to: string; income: string; expense: string; net: string };
}

export interface Bill {
  id: string;
  description: string;
  amount: string;
  day_of_month: number;
  category: CatRef;
  start_month: string;
  end_month: string | null;
  is_active: boolean;
}

export interface BillInput {
  description: string;
  amount: string;
  day_of_month: number;
  category_id: string | null;
  start_month: string | null;
  end_month: string | null;
}

export interface ProjectionMonth {
  month: string;
  income: string;
  income_source: "promises" | "average" | "none";
  bills: string;
  installments: string;
  financing: string;
  variable: string;
  envelopes?: string;
  expense: string;
  net: string;
  cumulative: string;
  savings_rate: string | null;
  meets_goal: boolean | null;
}

export interface Projection {
  baseline: {
    average_expense: string;
    average_income: string;
    months_used: number;
    bills_monthly: string;
    financing_monthly: string;
    envelopes_monthly?: string;
    variable_estimate: string;
    variable_source: "auto" | "manual";
    goal_pct: string | null;
    day_to_day: {
      total: string;
      installments: string;
      bills: string;
      financing: string;
      day_to_day: string;
    } | null;
  };
  months: ProjectionMonth[];
  total_income: string;
  total_expense: string;
  total_net: string;
  first_negative_month: string | null;
}

export type AmortizationSystem = "price" | "sac";
export type ExtraMode = "term" | "payment";

export interface ScheduleRow {
  kind: "installment" | "grace" | "extra";
  status: "paid" | "estimated" | "projected";
  number: number | null;
  due_date: string;
  amortization: string;
  interest: string;
  correction: string;
  fees: string;
  total: string;
  balance_after: string | null;
  paid_on: string | null;
  paid_amount: string | null;
  entry_id: string | null;
  removable: boolean;
}

export interface FinancingSummary {
  id: string;
  name: string;
  lender: string | null;
  system: AmortizationSystem;
  principal: string;
  annual_rate: string;
  term_months: number;
  first_due: string;
  signed_on: string | null;
  index_name: string | null;
  index_monthly_pct: string;
  monthly_fees: string;
  property_value: string | null;
  down_payment: string | null;
  asset_value: string | null;
  total_cost: string | null;
  cet_pct: string | null;
  source: "manual" | "import";
  notes: string | null;
  is_active: boolean;
  current_balance: string;
  balance_estimated: boolean;
  last_statement_date: string | null;
  paid_installments: number;
  remaining_installments: number;
  next_due: string | null;
  next_payment: string | null;
  end_date: string | null;
  amortized_pct: string;
  paid_so_far: string;
  paid_installments_total: string;
  paid_extras_total: string;
  paid_principal: string;
  paid_charges: string;
  paid_confirmed: number;
  interest_remaining: string;
  total_remaining: string;
}

export interface FinancingDetail extends FinancingSummary {
  history: ScheduleRow[];
  projection: ScheduleRow[];
}

export interface FinancingInput {
  name: string;
  lender: string | null;
  system: AmortizationSystem;
  principal: string;
  annual_rate: string;
  term_months: number;
  first_due: string;
  index_name: string | null;
  index_monthly_pct: string;
  monthly_fees: string;
  down_payment?: string | null;
  property_value?: string | null;
}

export interface ExtraSimulation {
  amount: string;
  mode: ExtraMode;
  base_end: string | null;
  new_end: string | null;
  months_saved: number;
  base_payment: string | null;
  new_payment: string | null;
  interest_saved: string;
  total_saved: string;
}

export interface FinancingContract {
  lender: string | null;
  system: AmortizationSystem;
  principal: string;
  annual_rate: string;
  term_months: number;
  signed_on: string | null;
  first_due: string | null;
  index_name: string | null;
  property_value: string | null;
  cet_pct: string | null;
  entries: unknown[];
}

export interface FinancingImportPreview {
  contract: FinancingContract;
  suggested_name: string;
  index_monthly_pct: string;
  monthly_fees: string;
  current_balance: string | null;
  installments_found: number;
  paid_found: number;
  extras_found: number;
  match_id: string | null;
  match_name: string | null;
  warnings: string[];
}

// ------------------------------------------------------------------ ações

export type StockAssetType = "acao" | "fii" | "etf" | "bdr";

export interface StockPosition {
  ticker: string;
  name: string | null;
  asset_type: StockAssetType;
  quantity: string;
  average_price: string;
  cost: string;
  price: string | null;
  day_change_pct: string | null;
  value: string | null;
  result: string | null;
  result_pct: string | null;
  weight: string | null;
  incomes_12m: string;
  yield_on_cost_12m: string | null;
}

export interface StockTaxMonth {
  month: string;
  sales_acoes: string;
  sales_total: string;
  result_acoes: string;
  result_comum: string;
  result_fii: string;
  exempt: boolean;
  exempt_profit: string;
  taxable: string;
  tax: string;
  irrf: string;
  darf: string;
  carried: string;
  due_date: string | null;
  losses_comum: string;
  losses_fii: string;
}

export interface StockTrade {
  id: string;
  ticker: string;
  asset_type: StockAssetType;
  side: "buy" | "sell" | "split";
  date: string;
  quantity: string;
  price: string;
  fees: string;
  total: string;
  note: string | null;
}

export interface StockIncome {
  id: string;
  ticker: string;
  kind: "dividendo" | "jcp" | "rendimento";
  date: string;
  amount: string;
  note: string | null;
}

export interface StocksOverview {
  cached_at?: string | null;
  value: string;
  cost: string;
  result: string;
  result_pct: string | null;
  realized_year: string;
  incomes_12m: string;
  incomes_by_year: Record<string, string>;
  month_sales_acoes: string;
  exemption_left: string;
  positions: StockPosition[];
  allocation: { asset_type: StockAssetType; value: string; weight: string }[];
  tax_months: StockTaxMonth[];
  trades: StockTrade[];
  incomes: StockIncome[];
  quotes_as_of: string | null;
  quotes_missing: string[];
  disclaimer: string;
}

// ------------------------------------------------------------- divisões

export interface SplitMember {
  user_id: string | null;
  name: string;
}

export interface SplitParticipant {
  id: string;
  name: string;
  user_id: string | null;
  weight: number;
  household: boolean;
  household_workspace_id: string | null;
  members: SplitMember[];
  is_me: boolean;
  paid: string;
  share: string;
  net: string;
}

export interface SplitSummary {
  id: string;
  name: string;
  status: "open" | "closed";
  workspace_name: string;
  people: number;
  parties: number;
  total_spent: string;
  my_net: string | null;
  updated_at: string;
}

export interface SplitDetail extends SplitSummary {
  is_owner: boolean;
  my_participant_id: string | null;
  created_by_name: string | null;
  per_person: string | null;
  participants: SplitParticipant[];
  expenses: {
    id: string;
    description: string;
    amount: string;
    date: string;
    paid_by: string;
    paid_by_name: string;
    among: string[];
    split_all: boolean;
    transaction_id?: string | null;
    shares: Record<string, string>;
    created_by_name: string | null;
    can_delete: boolean;
  }[];
  payments: {
    id: string;
    from_participant: string;
    from_name: string;
    to_participant: string;
    to_name: string;
    amount: string;
    date: string;
    can_delete: boolean;
  }[];
  settlements: { from_participant: string; from_name: string; to_participant: string; to_name: string; amount: string }[];
}

export interface SplitJoinOption {
  workspace_id: string;
  name: string;
  members: SplitMember[];
}

export interface CryptoSavedPeriod {
  id: string;
  name: string;
  date_from: string;
  date_to: string;
  ongoing: boolean;
  assets: CryptoPeriodAsset[];
}

export interface CryptoSavedPeriodInput {
  name: string;
  date_from: string;
  date_to: string | null;
}

export interface AuthSession {
  id: string;
  started_at: string;
  last_used_at: string;
  expires_at: string;
  user_agent: string | null;
  current: boolean;
}

// ------------------------------------------------------------- orçamentos e fechamento

export interface CategoryBudget {
  category: CatRef;
  amount: string;
  spent: string;
  remaining: string;
  pct: string;
  status: "ok" | "warning" | "over";
  projected: string | null;
  average: string;
}

export interface BudgetsData {
  month: string;
  current: boolean;
  day: number | null;
  days_in_month: number;
  total_budget: string;
  total_spent: string;
  budgets: CategoryBudget[];
  suggestions: { category: CatRef; average: string; suggested: string }[];
}

export interface SpendingAnomaly {
  category: CatRef;
  spent: string;
  average: string;
  projected: string;
  kind: "above" | "pace";
  text: string;
}

export interface CategoryChange {
  category: CatRef | null;
  amount: string;
  average: string;
  diff: string;
}

export interface MonthClose {
  month: string;
  income: string;
  expense: string;
  net: string;
  savings_rate: string | null;
  goal_pct: string | null;
  met_goal: boolean | null;
  previous_expense: string | null;
  transactions: number;
  increases: CategoryChange[];
  decreases: CategoryChange[];
  biggest: { id: string; date: string; description: string; amount: string; category: CatRef | null }[];
  budgets_kept: number;
  budgets_over: CategoryBudget[];
  headline: string;
}

export interface BillSuggestion {
  key: string;
  description: string;
  amount: string;
  median: string;
  day_of_month: number;
  category: CatRef;
  months: number;
  last_date: string;
}

export interface ImportReminder {
  key: string;
  account_name: string;
  kind: "card" | "checking";
  text: string;
}

export interface SavingsGoal {
  id: string;
  name: string;
  icon: string | null;
  target_amount: string;
  target_date: string;
  saved_amount: string;
  in_reserve: boolean;
  reserve_amount: string;
  remaining: string;
  progress: string;
  months_left: number;
  monthly_needed: string;
  status: "achieved" | "on_track" | "late" | "overdue";
  achieved_at: string | null;
}

export interface GoalsData {
  goals: SavingsGoal[];
  monthly_needed: string;
  projected_surplus: string | null;
  fits: "yes" | "tight" | "no" | null;
  text: string;
}

export interface CryptoEntry {
  id: string;
  occurred_at: string;
  chain: string;
  quantity: string;
  day_cost_brl: string | null;
  day_cost_usd: string | null;
  cost_brl: string | null;
  cost_usd: string | null;
  manual: boolean;
}

export interface WealthData {
  cached_at?: string | null;
  envelopes?: string;
  parts: { key: "goods" | "paid" | "cash" | "reserve" | "stocks" | "crypto" | "debts"; label: string; value: string; detail: string | null }[];
  assets: string;
  debts: string;
  total: string;
  total_without_debts: string;
  goods: WealthGood[];
  change: string | null;
  history: { month: string; assets: string; debts: string; total: string }[];
  notes: string[];
}

export interface TaxReport {
  year: number;
  assets: { group: string; code: string | null; name: string; discrimination: string; previous: string; current: string }[];
  incomes: { kind: "dividendo" | "rendimento" | "jcp"; ticker: string; amount: string }[];
  incomes_total: Record<string, string>;
  debts: { name: string; lender: string | null; previous: string; current: string; paid_in_year: string }[];
  stock_months: { month: string; sales_acoes: string; result: string; exempt: boolean; darf: string; due_date: string | null }[];
  darf_total: string;
  exempt_profit_total: string;
  crypto_months: CryptoTaxMonth[];
  crypto_tax_total: string;
  notes: string[];
}

export interface MemberSpending {
  user_id: string | null;
  name: string;
  expense: string;
  income: string;
  share: string;
}

export interface PayoffScenario {
  key: "base" | "amortize" | "invest" | "fgts" | "fgts_amortize" | "fgts_invest";
  title: string;
  note: string;
  end: string | null;
  months: number;
  months_saved: number;
  charges: string;
  earnings: string;
  net_cost: string;
  saved: string;
  best: boolean;
}

export interface PayoffResult {
  selic: string;
  selic_source: "bcb" | "fallback" | "manual";
  net_rate: string;
  verdict: string;
  fgts_balance: string;
  fgts_monthly: string;
  scenarios: PayoffScenario[];
}

export interface FgtsHolder {
  id: string;
  name: string;
  gross_salary: string;
  balance: string;
  balance_date: string | null;
  monthly_deposit: string;
}

export interface WealthGood {
  id: string;
  kind: "carro" | "moto" | "apartamento" | "casa" | "terreno" | "outro";
  name: string;
  value: string;
  purchase_value: string | null;
  purchase_date: string | null;
  financing_id: string | null;
  financing_name: string | null;
  financing_balance: string | null;
  financing_paid?: string | null;
}

export interface AccountBalanceView {
  account_id: string;
  account_name: string;
  estimate: string | null;
  as_of: string | null;
  snapshots: { id: string; date: string; amount: string; source: "manual" | "statement" | "pluggy" }[];
  gaps: { date_from: string; date_to: string; expected: string; reported: string; diff: string; text: string }[];
}

export interface CardInvoice {
  closing: string;
  period_start: string | null;
  due: string;
  due_estimated: boolean;
  total: string;
  purchases: number;
  installments: string;
  status: "paid" | "open" | "overdue";
  paid_on: string | null;
}

export interface CardOverview {
  account_id: string;
  name: string;
  institution: Institution;
  limit: string | null;
  due_day: number | null;
  invoices: CardInvoice[];
  open_total: string;
  open_count: number;
  next_closing: string | null;
  future: { month: string; amount: string }[];
  future_total: string;
  used: string;
  available: string | null;
  future_share: string | null;
}

export interface SplitParts {
  parent_id: string;
  total: string;
  parts: { id: string; category: (Ref & { icon: string | null }) | null; amount: string }[];
}

export interface TagSummary {
  tag: string;
  count: number;
  expense: string;
  income: string;
  first_date: string;
  last_date: string;
}

export interface DueEvent {
  key: string;
  date: string;
  kind: "bill" | "card" | "financing" | "darf";
  title: string;
  amount: string;
  status: "paid" | "due" | "past";
  estimated: boolean;
  note: string | null;
  url: string;
}

export interface DueCalendar {
  month: string;
  events: DueEvent[];
  total_due: string;
}

export interface ReviewTx {
  id: string;
  date: string;
  description: string;
  amount: string;
  kind: TransactionKind;
  account: string;
  imported: boolean;
}

export interface MonthReview {
  month: string;
  uncategorized_count: number;
  uncategorized: ReviewTx[];
  duplicates: { key: string; a: ReviewTx; b: ReviewTx }[];
  bill_suggestions: { key: string; description: string; amount: string; day_of_month: number }[];
  bill_suggestions_count: number;
  statements: { account_id: string; account_name: string; text: string }[];
  previous_month: string;
  previous_headline: string | null;
  open_items: number;
  envelopes?: { id: string; name: string; missing: string }[];
  open_finance?: string[];
}

export interface B3Import {
  file_kind: "negociacao" | "movimentacao";
  new_trades: number;
  new_incomes: number;
  duplicates: number;
  ignored: Record<string, number>;
  rows: {
    date: string;
    kind: "buy" | "sell" | "split" | "bonus" | "dividendo" | "jcp" | "rendimento";
    ticker: string;
    quantity: string | null;
    price: string | null;
    amount: string | null;
    duplicate: boolean;
  }[];
  error: string | null;
  imported: boolean;
}

export interface AskAnswer {
  understood: boolean;
  answer: string;
  interpretation: string[];
  details: { label: string; value: string; hint: string | null }[];
  suggestions: string[];
}

export interface Envelope {
  id: string;
  name: string;
  icon: string | null;
  target_amount: string | null;
  monthly_amount: string | null;
  start_date: string;
  categories: { id: string; name: string; icon: string | null }[];
  balance: string;
  progress: string | null;
  deposited_this_month: string;
  spent_this_month: string;
  missing_this_month: string;
  recent: EnvelopeMove[];
  /** Chegar no alvo até esta data (opcional): define quanto guardar por mês. */
  target_date?: string | null;
  months_left?: number | null;
  needed_per_month?: string | null;
  on_track?: boolean | null;
}

export interface EnvelopesData {
  envelopes: Envelope[];
  total_balance: string;
  missing_this_month: string;
}

export interface EnvelopeInput {
  name: string;
  icon: string | null;
  target_amount: string | null;
  monthly_amount: string | null;
  category_ids: string[];
  start_date?: string | null;
  target_date?: string | null;
}

export interface EnvelopeMove {
  id: string;
  date: string;
  kind: "deposit" | "withdraw" | "spend";
  description: string;
  amount: string;
  note: string | null;
}

// ------------------------------------------------------------- Open Finance (Meu Pluggy)

export interface OpenFinanceAccount {
  id: string;
  item_id: string;
  name: string;
  type: "checking" | "credit_card";
  number_hint: string | null;
  account: Ref | null;
  ignored: boolean;
  suggested_account_id: string | null;
  synced_until: string | null;
  last_imported: number | null;
}

export interface OpenFinance {
  available: boolean;
  connection: {
    client_id_hint: string;
    secret_expires_on?: string | null;
    secret_expiry_estimated?: boolean;
    notices?: { key: string; level: "soon" | "expired"; text: string; due: string | null }[];
    status: "ok" | "expired" | "invalid" | "error";
    last_error: string | null;
    last_sync_at: string | null;
    synced_today: boolean;
    items: { item_id: string; connector_name: string | null; status: string | null; consent_expires_at: string | null }[];
    accounts: OpenFinanceAccount[];
  } | null;
}

export interface OpenFinanceSync {
  ran: boolean;
  message: string;
  imported: number;
  accounts: { name: string; imported: number }[];
  pending_accounts: number;
}

// ------------------------------------------------------------- aplicações e resgates

export interface InvestmentFlowMonth {
  month: string;
  applied: string;
  redeemed: string;
  rebalanced_out: string;
  rebalanced_in: string;
  net: string;
}

export interface InvestmentFlows {
  months: InvestmentFlowMonth[];
  applied: string;
  redeemed: string;
  net: string;
  candidates: number;
}

export interface InvestmentFlowCandidate {
  id: string;
  date: string;
  description: string;
  amount: string;
  kind: "transfer" | "expense" | "income";
  account: Ref;
  action: "application" | "redemption";
}
