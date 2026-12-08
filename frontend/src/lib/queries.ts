"use client";

import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api, toQuery } from "./api";
import { useAuth } from "./auth-context";
import type {
  EnvelopeInput,
  EnvelopesData,
  AskAnswer,
  SplitParts,
  TagSummary,
  DueCalendar,
  MonthReview,
  CardOverview,
  CryptoSale,
  AccountBalanceView,
  FgtsHolder,
  MemberSpending,
  TaxReport,
  WealthData,
  CryptoEntry,
  GoalsData,
  BillSuggestion,
  ImportReminder,
  BudgetsData,
  MonthClose,
  SpendingAnomaly,
  CryptoSavedPeriodInput,
  SplitDetail,
  SplitJoinOption,
  SplitSummary,
  StockAssetType,
  StocksOverview,
  AddressResult,
  ReserveCandidate,
  Bill,
  BillInput,
  ExtraMode,
  ExtraSimulation,
  FinancingContract,
  FinancingDetail,
  FinancingImportPreview,
  FinancingInput,
  FinancingSummary,
  Projection,
  Report,
  Account,
  BtcAnalysis,
  CategorizationRule,
  CategorizationStats,
  CategorySuggestion,
  CryptoChain,
  CryptoPortfolio,
  Dashboard,
  Invite,
  InviteCreated,
  Member,
  Reserve,
  SalaryPromise,
  SalaryPromiseInput,
  Simulation,
  SimulationInput,
  SyncResult,
  Workspace,
  ImportBatch,
  ImportItem,
  ImportPreview,
  AccountType,
  Category,
  CategoryKind,
  Institution,
  Transaction,
  TransactionFilters,
  TransactionInput,
  TransactionKind,
  TransactionPage,
  OpenFinance,
  OpenFinanceSync,
  InvestmentFlowCandidate,
  InvestmentFlows,
} from "./types";

// Toda chave inclui o workspace: trocar Pessoal ↔ Grupo nunca mistura dados.
function useWorkspaceKey(): string {
  return useAuth().activeWorkspace?.id ?? "none";
}

// ------------------------------------------------------------------ contas

export function useAccounts() {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["accounts", ws],
    queryFn: () => api<Account[]>("/accounts"),
  });
}

export function useCreateAccount() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { name: string; type: AccountType; institution: Institution; owner_id?: string | null }) =>
      api<Account>("/accounts", { method: "POST", json: input }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["accounts", ws] }),
  });
}

export function useCards() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["cards", ws], queryFn: () => api<CardOverview[]>("/cards") });
}

export function useUpdateCardSettings() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...json }: { id: string; card_limit?: string; card_due_day?: number }) =>
      api<Account>(`/accounts/${id}`, { method: "PATCH", json }),
    onSuccess: () => {
      for (const key of ["accounts", "cards"]) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

export function useCryptoSales(month: string | null, asset: string | null = null) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["crypto", ws, "portfolio", "sales", month, asset],
    queryFn: () => api<CryptoSale[]>(`/crypto/sales${toQuery({ month: month ?? undefined, asset: asset ?? undefined })}`),
    enabled: !!month || !!asset,
  });
}

export function useSetNotSale() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, not_sale }: { id: string; not_sale: boolean }) =>
      api<void>(`/crypto/movements/${id}/not-sale`, { method: "PUT", json: { not_sale } }),
    onSuccess: () => {
      for (const key of ["crypto", "tax-report"]) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

/** Quanto recebeu de verdade numa venda de cripto (null = valor de mercado do dia). */
export function useSetSaleProceeds() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, proceeds_brl }: { id: string; proceeds_brl: string | null }) =>
      api<void>(`/crypto/sales/${id}/proceeds`, { method: "PUT", json: { proceeds_brl } }),
    onSuccess: () => {
      for (const key of ["crypto", "tax-report"]) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

export function useSetAccountOwner() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, owner_id }: { id: string; owner_id: string }) =>
      api<Account>(`/accounts/${id}`, { method: "PATCH", json: { owner_id } }),
    onSuccess: () => {
      for (const key of ["accounts", "members-spending"]) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

/** Grupos onde a conta também aparece. Muda o que outros espaços veem: recarrega tudo. */
export function useSetAccountShares() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, workspace_ids }: { id: string; workspace_ids: string[] }) =>
      api<Account>(`/accounts/${id}/shares`, { method: "PUT", json: { workspace_ids } }),
    onSuccess: () => qc.invalidateQueries(),
  });
}

export function useArchiveAccount() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/accounts/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["accounts", ws] }),
  });
}

// --------------------------------------------------------------- categorias

export function useCategories() {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["categories", ws],
    queryFn: () => api<Category[]>("/categories"),
    staleTime: 5 * 60 * 1000,
  });
}

export function useCreateCategory() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { kind: CategoryKind; name: string; icon: string | null }) =>
      api<Category>("/categories", { method: "POST", json: input }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["categories", ws] }),
  });
}

export function useArchiveCategory() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/categories/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["categories", ws] }),
  });
}

// --------------------------------------------------------------- transações

export const TRANSACTIONS_PAGE = 50;

/**
 * Extrato em páginas de 50 (offset). "Mostrar mais" busca só a próxima página, então meses com
 * muitos lançamentos não esbarram no limite de 200 por pedido da API.
 */
export function useTransactions(filters: Omit<TransactionFilters, "limit" | "offset">) {
  const ws = useWorkspaceKey();
  return useInfiniteQuery({
    queryKey: ["transactions", ws, filters, "pages"],
    queryFn: ({ pageParam }) =>
      api<TransactionPage>(`/transactions${toQuery({ ...filters, limit: TRANSACTIONS_PAGE, offset: pageParam })}`),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => {
      const loaded = pages.reduce((n, p) => n + p.items.length, 0);
      return loaded < last.total && last.items.length > 0 ? loaded : undefined;
    },
    placeholderData: keepPreviousData,
  });
}

export function useSaveTransaction() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: TransactionInput }) =>
      id
        ? api<Transaction>(`/transactions/${id}`, { method: "PATCH", json: input })
        : api<Transaction>("/transactions", { method: "POST", json: input }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["transactions", ws] });
      qc.invalidateQueries({ queryKey: ["dashboard", ws] });
      qc.invalidateQueries({ queryKey: ["categorization", ws] });
    },
  });
}

export function useTags() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["transactions", ws, "tags"], queryFn: () => api<TagSummary[]>("/transactions/tags") });
}

export function useSplitParts(id: string, enabled: boolean) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["transactions", ws, "split", id],
    queryFn: () => api<SplitParts>(`/transactions/${id}/split`),
    enabled,
  });
}

export function useSaveSplit() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, parts }: { id: string; parts: { category_id: string | null; amount: string }[] }) =>
      api<SplitParts>(`/transactions/${id}/split`, { method: "PUT", json: { parts } }),
    onSuccess: () => {
      for (const key of ["transactions", "dashboard", "reports", "review"]) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

export function useDeleteTransaction() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/transactions/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["transactions", ws] });
      qc.invalidateQueries({ queryKey: ["dashboard", ws] });
    },
  });
}

// --------------------------------------------------------------- importação

export function previewImport(accountId: string, file: File, password?: string) {
  const headers: Record<string, string> = { "Content-Type": "application/octet-stream" };
  if (password) headers["X-File-Password"] = encodeURIComponent(password);
  return api<ImportPreview>(`/imports/preview${toQuery({ account_id: accountId })}`, {
    method: "POST",
    body: file,
    headers,
  });
}

export const IMPORTS_PAGE = 10;

/** Histórico paginado: 10 por vez, "Mostrar mais" busca as próximas. */
export function useImports() {
  const ws = useWorkspaceKey();
  return useInfiniteQuery({
    queryKey: ["imports", ws],
    queryFn: ({ pageParam }) =>
      api<ImportBatch[]>(`/imports${toQuery({ limit: IMPORTS_PAGE + 1, offset: pageParam })}`),
    initialPageParam: 0,
    // Pede 1 a mais só para saber se existe próxima página.
    getNextPageParam: (last, pages) => (last.length > IMPORTS_PAGE ? pages.length * IMPORTS_PAGE : undefined),
    select: (data) => data.pages.flatMap((page) => page.slice(0, IMPORTS_PAGE)),
  });
}

export interface ImportCommitInput {
  account_id: string;
  institution: string;
  statement_kind: string;
  file_format: string;
  file_sha256: string;
  period_start: string | null;
  period_end: string | null;
  items: ImportItem[];
  balance_date?: string | null;
  balance_amount?: string | null;
}

export function useCommitImport() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: ImportCommitInput) =>
      api<{ batch_id: string; imported: number; skipped: number }>("/imports/commit", {
        method: "POST",
        json: input,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["transactions", ws] });
      qc.invalidateQueries({ queryKey: ["dashboard", ws] });
      qc.invalidateQueries({ queryKey: ["imports", ws] });
      qc.invalidateQueries({ queryKey: ["reminders", ws] });
      qc.invalidateQueries({ queryKey: ["account-balances", ws] });
      qc.invalidateQueries({ queryKey: ["categorization", ws] });
    },
  });
}

export function useRevertImport() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<{ removed: number }>(`/imports/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["transactions", ws] });
      qc.invalidateQueries({ queryKey: ["dashboard", ws] });
      qc.invalidateQueries({ queryKey: ["imports", ws] });
      qc.invalidateQueries({ queryKey: ["reminders", ws] });
      qc.invalidateQueries({ queryKey: ["account-balances", ws] });
    },
  });
}

// ------------------------------------------------------ categorização

export function suggestCategory(description: string, kind: TransactionKind) {
  return api<CategorySuggestion>(`/categorization/suggest${toQuery({ description, kind })}`);
}

/** Fontes que vêm do histórico do usuário (e não de palavras-chave fixas). */
export function isLearned(source: string | null | undefined): boolean {
  return source === "rule_exact" || source === "rule_contains" || source === "similarity";
}

export function useCategorizationStats() {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["categorization", ws, "stats"],
    queryFn: () => api<CategorizationStats>("/categorization/stats"),
  });
}

export function useCategorizationRules() {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["categorization", ws, "rules"],
    queryFn: () => api<CategorizationRule[]>("/categorization/rules"),
  });
}

export function useDeleteRule() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/categorization/rules/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["categorization", ws] }),
  });
}

export function useApplyRules() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<{ updated: number }>("/categorization/apply", { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["categorization", ws] });
      qc.invalidateQueries({ queryKey: ["transactions", ws] });
      qc.invalidateQueries({ queryKey: ["dashboard", ws] });
    },
  });
}

// --------------------------------------------------------------- dashboard

export function useDashboard(range: { date_from: string; date_to: string; months?: number }) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["dashboard", ws, range],
    queryFn: () => api<Dashboard>(`/dashboard${toQuery(range)}`),
    placeholderData: keepPreviousData,
  });
}

export function useUpdateSavingsGoal() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  const { reload } = useAuth();
  return useMutation({
    mutationFn: (pct: number | null) =>
      api<unknown>("/workspaces/current", {
        method: "PATCH",
        json: { savings_goal_pct: pct === null ? null : pct.toFixed(2) },
      }),
    onSuccess: async () => {
      await reload();
      qc.invalidateQueries({ queryKey: ["dashboard", ws] });
    },
  });
}

// ------------------------------------------------------------------ grupos

export function useMembers(enabled: boolean) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["members", ws],
    queryFn: () => api<Member[]>("/workspaces/current/members"),
    enabled,
  });
}

export function useInvites(enabled: boolean) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["invites", ws],
    queryFn: () => api<Invite[]>("/workspaces/current/invites"),
    enabled,
  });
}

function useGroupMutation<TInput, TOutput>(fn: (input: TInput) => Promise<TOutput>, keys: string[]) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => keys.forEach((k) => qc.invalidateQueries({ queryKey: [k, ws] })),
  });
}

export function useCreateInvite() {
  return useGroupMutation(
    (input: { email: string | null; role: "admin" | "member" }) =>
      api<InviteCreated>("/workspaces/current/invites", { method: "POST", json: input }),
    ["invites"],
  );
}

export function useRevokeInvite() {
  return useGroupMutation(
    (id: string) => api<void>(`/workspaces/current/invites/${id}`, { method: "DELETE" }),
    ["invites"],
  );
}

export function useChangeRole() {
  return useGroupMutation(
    ({ userId, role }: { userId: string; role: "admin" | "member" }) =>
      api<void>(`/workspaces/current/members/${userId}`, { method: "PATCH", json: { role } }),
    ["members"],
  );
}

export function useRemoveMember() {
  return useGroupMutation(
    (userId: string) => api<void>(`/workspaces/current/members/${userId}`, { method: "DELETE" }),
    ["members"],
  );
}

export function createGroup(name: string) {
  return api<Workspace>("/workspaces", { method: "POST", json: { name } });
}

export function renameGroup(name: string) {
  return api<Workspace>("/workspaces/current", { method: "PATCH", json: { name } });
}

export function deleteGroup(confirmName: string) {
  return api<void>("/workspaces/current", { method: "DELETE", json: { confirm_name: confirmName } });
}

export function inviteLink(token: string): string {
  return `${window.location.origin}/convite/${token}`;
}

// ------------------------------------------------- promessas e simulador

export function usePromises() {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["promises", ws],
    queryFn: () => api<SalaryPromise[]>("/salary-promises"),
  });
}

function usePromiseMutation<TInput>(fn: (input: TInput) => Promise<unknown>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["promises", ws] });
      qc.invalidateQueries({ queryKey: ["dashboard", ws] });
    },
  });
}

export function useCreatePromise() {
  return usePromiseMutation((input: SalaryPromiseInput) =>
    api<SalaryPromise>("/salary-promises", { method: "POST", json: input }),
  );
}

export function useUpdatePromise() {
  return usePromiseMutation(({ id, patch }: { id: string; patch: Partial<SalaryPromiseInput> & { is_active?: boolean } }) =>
    api<SalaryPromise>(`/salary-promises/${id}`, { method: "PATCH", json: patch }),
  );
}

export function useDeletePromise() {
  return usePromiseMutation((id: string) => api<void>(`/salary-promises/${id}`, { method: "DELETE" }));
}

export function useSimulate() {
  return useMutation({
    mutationFn: (input: SimulationInput) => api<Simulation>("/simulator", { method: "POST", json: input }),
  });
}

// ------------------------------------------------------------ investimentos

export function useReserve() {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["reserve", ws],
    queryFn: () => api<Reserve>("/investments/reserve"),
  });
}

function useReserveMutation<TInput>(fn: (input: TInput) => Promise<Reserve | void>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (data) qc.setQueryData(["reserve", ws], data);
      else qc.invalidateQueries({ queryKey: ["reserve", ws] });
      qc.invalidateQueries({ queryKey: ["goals", ws] }); // aportes podem ser de um objetivo
    },
  });
}

export function useUpdateReserve() {
  return useReserveMutation((input: { target_months: number; target_amount_override: string | null }) =>
    api<Reserve>("/investments/reserve", { method: "PUT", json: input }),
  );
}

export function useAddReserveMovement() {
  return useReserveMutation(
    (input: {
      kind: "opening" | "deposit" | "withdraw"; amount: string; date: string | null; note: string | null;
      goal_id?: string | null;
    }) =>
      api<Reserve>("/investments/reserve/movements", { method: "POST", json: input }),
  );
}

export function useDeleteReserveMovement() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/investments/reserve/movements/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      for (const key of ["reserve", "reserve-candidates", "transactions", "dashboard", "report"]) {
        qc.invalidateQueries({ queryKey: [key, ws] });
      }
    },
  });
}

export function useSetReserveBalance() {
  return useReserveMutation((input: { balance: string; date: string | null }) =>
    api<Reserve>("/investments/reserve/balance", { method: "POST", json: input }),
  );
}

export function useReserveCandidates(enabled: boolean) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["reserve-candidates", ws],
    queryFn: () => api<ReserveCandidate[]>("/investments/reserve/candidates"),
    enabled,
  });
}

export function useLinkReserve() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { transaction_id: string; as_transfer: boolean }) =>
      api<Reserve>("/investments/reserve/link", { method: "POST", json: input }),
    onSuccess: (data) => {
      qc.setQueryData(["reserve", ws], data);
      for (const key of ["reserve-candidates", "transactions", "dashboard", "report"]) {
        qc.invalidateQueries({ queryKey: [key, ws] });
      }
    },
  });
}

// ------------------------------------------------------------------- cripto

export function useCryptoChains() {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["crypto", ws, "chains"],
    queryFn: () => api<CryptoChain[]>("/crypto/chains"),
    staleTime: 10 * 60 * 1000,
  });
}

export function useCryptoPortfolio(period?: { date_from?: string; date_to?: string }) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["crypto", ws, "portfolio", period ?? null],
    queryFn: () => api<CryptoPortfolio>(`/crypto/portfolio${toQuery(period ?? {})}`),
    staleTime: 60 * 1000,
    refetchInterval: (q) => refetchWhileCached(q.state.data, 90 * 1000),
    placeholderData: keepPreviousData,
  });
}

function useCryptoMutation<TInput, TOutput>(fn: (input: TInput) => Promise<TOutput>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["crypto", ws, "portfolio"] }),
  });
}

export function useAddWallet() {
  return useCryptoMutation((input: { chain: string; address: string; label: string | null }) =>
    api<SyncResult>("/crypto/wallets", { method: "POST", json: input }),
  );
}

export function useAddAddress() {
  return useCryptoMutation((input: { address: string; label: string | null }) =>
    api<AddressResult>("/crypto/addresses", { method: "POST", json: input }),
  );
}

export function useSyncWallet() {
  return useCryptoMutation(({ id, full }: { id: string; full?: boolean }) =>
    api<SyncResult>(`/crypto/wallets/${id}/sync${full ? "?full=true" : ""}`, { method: "POST" }),
  );
}

export function useCryptoEntries(asset: string | null) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["crypto-entries", ws, asset],
    queryFn: () => api<CryptoEntry[]>(`/crypto/entries${toQuery({ asset: asset ?? "" })}`),
    enabled: Boolean(asset),
  });
}

export function useSetEntryCost() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, cost_brl }: { id: string; cost_brl: string | null }) =>
      api<void>(`/crypto/entries/${id}/cost`, { method: "PUT", json: cost_brl ? { cost_brl } : {} }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["crypto-entries", ws] });
      qc.invalidateQueries({ queryKey: ["crypto", ws] });
    },
  });
}

export function useSaveCryptoPeriod() {
  return useCryptoMutation(async ({ id, ...input }: CryptoSavedPeriodInput & { id?: string }): Promise<void> => {
    if (id) await api<void>(`/crypto/periods/${id}`, { method: "PUT", json: input });
    else await api<{ id: string }>("/crypto/periods", { method: "POST", json: input });
  });
}

export function useDeleteCryptoPeriod() {
  return useCryptoMutation((id: string) => api<void>(`/crypto/periods/${id}`, { method: "DELETE" }));
}

export function useDeleteWallet() {
  return useCryptoMutation((id: string) => api<void>(`/crypto/wallets/${id}`, { method: "DELETE" }));
}

/** Ao abrir a aba Cripto: atualiza só as carteiras lidas há mais de 1 hora. */
export function useSyncStale() {
  return useCryptoMutation(() => api<{ synced: number }>("/crypto/sync-stale", { method: "POST" }));
}

export function useBtcAnalysis(range: string, currency: "usd" | "brl") {
  return useQuery({
    queryKey: ["btc-analysis", range, currency],
    queryFn: () => api<BtcAnalysis>(`/crypto/analysis/btc${toQuery({ range, currency })}`),
    staleTime: 15 * 60 * 1000,
    placeholderData: keepPreviousData,
  });
}

// ------------------------------------------------- relatórios e planejamento

export function useReport(params: { year?: number; date_from?: string; date_to?: string }) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["report", ws, params],
    queryFn: () => api<Report>(`/reports${toQuery(params)}`),
    placeholderData: keepPreviousData,
  });
}

export function useProjection(months: number, variable: number | null, enabled = true) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["projection", ws, months, variable],
    queryFn: () => api<Projection>(`/projection${toQuery({ months, variable: variable ?? undefined })}`),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useBills() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["bills", ws], queryFn: () => api<Bill[]>("/bills") });
}

function usePlanningMutation<TInput, TOut>(fn: (input: TInput) => Promise<TOut>, keys: string[]) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      for (const key of [...keys, "projection"]) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

export function useCreateBill() {
  return usePlanningMutation(
    (input: BillInput) => api<Bill>("/bills", { method: "POST", json: input }),
    ["bills", "bill-suggestions"],
  );
}

export function useBillSuggestions() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["bill-suggestions", ws], queryFn: () => api<BillSuggestion[]>("/bills/suggestions") });
}

export function useDismissBillSuggestion() {
  return usePlanningMutation(
    (key: string) => api<void>("/bills/suggestions/dismiss", { method: "POST", json: { key } }),
    ["bill-suggestions"],
  );
}

export function useImportReminders() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["reminders", ws], queryFn: () => api<ImportReminder[]>("/reminders") });
}

export function useUpdateBill() {
  return usePlanningMutation(
    ({ id, patch }: { id: string; patch: Partial<BillInput> & { is_active?: boolean } }) =>
      api<Bill>(`/bills/${id}`, { method: "PATCH", json: patch }),
    ["bills"],
  );
}

export function useDeleteBill() {
  return usePlanningMutation((id: string) => api<void>(`/bills/${id}`, { method: "DELETE" }), ["bills"]);
}

// ------------------------------------------------------------ financiamentos

export function useFinancings() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["financings", ws], queryFn: () => api<FinancingSummary[]>("/financings") });
}

export function useFinancing(id: string | null) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["financings", ws, id],
    queryFn: () => api<FinancingDetail>(`/financings/${id}`),
    enabled: Boolean(id),
  });
}

const FIN_KEYS = ["financings"];

export function useCreateFinancing() {
  return usePlanningMutation(
    (input: FinancingInput) => api<FinancingDetail>("/financings", { method: "POST", json: input }),
    FIN_KEYS,
  );
}

export function useUpdateFinancing() {
  return usePlanningMutation(
    ({ id, patch }: { id: string; patch: Partial<FinancingInput> & { is_active?: boolean } }) =>
      api<FinancingDetail>(`/financings/${id}`, { method: "PATCH", json: patch }),
    FIN_KEYS,
  );
}

export function useDeleteFinancing() {
  return usePlanningMutation((id: string) => api<void>(`/financings/${id}`, { method: "DELETE" }), FIN_KEYS);
}

export function useAddExtra() {
  return usePlanningMutation(
    ({ id, ...body }: { id: string; date: string; amount: string; mode: ExtraMode }) =>
      api<FinancingDetail>(`/financings/${id}/extras`, { method: "POST", json: body }),
    FIN_KEYS,
  );
}

export function useDeleteFinancingEntry() {
  return usePlanningMutation(
    ({ id, entryId }: { id: string; entryId: string }) =>
      api<FinancingDetail>(`/financings/${id}/entries/${entryId}`, { method: "DELETE" }),
    FIN_KEYS,
  );
}

export function useSimulateExtra() {
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string; amount: string; mode: ExtraMode }) =>
      api<ExtraSimulation>(`/financings/${id}/simulate-extra`, { method: "POST", json: body }),
  });
}

export function previewFinancingImport(file: File, password?: string) {
  const headers: Record<string, string> = { "Content-Type": "application/octet-stream" };
  if (password) headers["X-File-Password"] = encodeURIComponent(password);
  return api<FinancingImportPreview>("/financings/import/preview", { method: "POST", body: file, headers });
}

export function useCommitFinancingImport() {
  return usePlanningMutation(
    (input: {
      financing_id: string | null;
      name: string;
      index_monthly_pct: string;
      monthly_fees: string;
      contract: FinancingContract;
    }) =>
      api<{ financing_id: string; created: boolean; entries_added: number; entries_updated: number }>(
        "/financings/import",
        { method: "POST", json: input },
      ),
    FIN_KEYS,
  );
}

// ------------------------------------------------------------------ ações

export function useStocks() {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["stocks", ws],
    queryFn: () => api<StocksOverview>("/stocks"),
    staleTime: 60 * 1000,
    refetchInterval: (q) => refetchWhileCached(q.state.data),
  });
}

function useStocksMutation<TInput>(fn: (input: TInput) => Promise<StocksOverview | void>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (data) qc.setQueryData(["stocks", ws], data);
      else qc.invalidateQueries({ queryKey: ["stocks", ws] });
    },
  });
}

export function useRefreshStocks() {
  return useStocksMutation(() => api<StocksOverview>("/stocks?refresh=true"));
}

export function useAddStockTrade() {
  return useStocksMutation(
    (input: {
      ticker: string;
      asset_type: StockAssetType;
      side: "buy" | "sell" | "split";
      date: string;
      quantity: string;
      price: string;
      fees: string;
      note: string | null;
    }) => api<StocksOverview>("/stocks/trades", { method: "POST", json: input }),
  );
}

export function useDeleteStockTrade() {
  return useStocksMutation((id: string) => api<void>(`/stocks/trades/${id}`, { method: "DELETE" }));
}

export function useAddStockIncome() {
  return useStocksMutation(
    (input: { ticker: string; kind: "dividendo" | "jcp" | "rendimento"; date: string; amount: string; note: string | null }) =>
      api<StocksOverview>("/stocks/incomes", { method: "POST", json: input }),
  );
}

export function useDeleteStockIncome() {
  return useStocksMutation((id: string) => api<void>(`/stocks/incomes/${id}`, { method: "DELETE" }));
}

export function lookupTicker(ticker: string) {
  return api<{ ticker: string; name: string | null; price: string | null; suggested_type: StockAssetType }>(
    `/stocks/quote/${encodeURIComponent(ticker)}`,
  );
}

// ------------------------------------------------------------- login

export function useAuthProviders() {
  return useQuery({
    queryKey: ["auth-providers"],
    queryFn: () =>
      api<{ google: boolean; password_reset_email: boolean; app_url: string }>("/auth/providers", { auth: false }),
    staleTime: 10 * 60 * 1000,
    retry: 1,
  });
}

// ------------------------------------------------------------- divisões
// Não dependem do workspace ativo: valem para tudo de que o usuário participa.

export function useSplits() {
  const { user } = useAuth();
  return useQuery({ queryKey: ["splits", user?.id], queryFn: () => api<SplitSummary[]>("/splits"), enabled: Boolean(user) });
}

export function useSplit(id: string) {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["splits", user?.id, id],
    queryFn: () => api<SplitDetail>(`/splits/${id}`),
    enabled: Boolean(user && id),
  });
}

export function useSplitJoinOptions(enabled = true) {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["split-join-options", user?.id],
    queryFn: () => api<SplitJoinOption[]>("/splits/join-options"),
    enabled: Boolean(user) && enabled,
  });
}

/** Mutação que devolve o detalhe atualizado da divisão. */
export function useSplitAction<TInput>(id: string, fn: (input: TInput) => Promise<SplitDetail | void>) {
  const { user } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (data) qc.setQueryData(["splits", user?.id, id], data);
      else qc.invalidateQueries({ queryKey: ["splits", user?.id, id] });
      qc.invalidateQueries({ queryKey: ["splits", user?.id], exact: true });
    },
  });
}

export function useCreateSplit() {
  const { user } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { name: string; member_ids: string[] | null }) =>
      api<SplitDetail>("/splits", { method: "POST", json: input }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["splits", user?.id], exact: true }),
  });
}

// ------------------------------------------------------------- orçamentos e fechamento

export function useBudgets(month: string) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["budgets", ws, month],
    queryFn: () => api<BudgetsData>(`/budgets${toQuery({ month })}`),
    placeholderData: keepPreviousData,
  });
}

export function useAnomalies() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["anomalies", ws], queryFn: () => api<SpendingAnomaly[]>("/insights/anomalies") });
}

export function useDueCalendar(month: string) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["calendar", ws, month],
    queryFn: () => api<DueCalendar>(`/calendar${toQuery({ month })}`),
    placeholderData: keepPreviousData,
  });
}

export function useMonthReview(month: string) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["review", ws, month],
    queryFn: () => api<MonthReview>(`/insights/review${toQuery({ month })}`),
    placeholderData: keepPreviousData,
  });
}

function useReviewMutation<TInput>(fn: (input: TInput) => Promise<unknown>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      for (const key of ["review", "transactions", "dashboard", "categorization"]) {
        qc.invalidateQueries({ queryKey: [key, ws] });
      }
    },
  });
}

export function useReviewCategorize() {
  return useReviewMutation(({ id, category_id }: { id: string; category_id: string }) =>
    api(`/transactions/${id}`, { method: "PATCH", json: { category_id } }),
  );
}

export function useReviewDeleteTx() {
  return useReviewMutation((id: string) => api<void>(`/transactions/${id}`, { method: "DELETE" }));
}

export function useNotDuplicate() {
  return useReviewMutation((key: string) =>
    api<void>("/insights/review/not-duplicate", { method: "POST", json: { key } }),
  );
}

export function useMonthClose(month: string) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["month-close", ws, month],
    queryFn: () => api<MonthClose>(`/insights/month-close${toQuery({ month })}`),
  });
}

function useBudgetMutation<TInput>(fn: (input: TInput) => Promise<unknown>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      for (const key of ["budgets", "month-close"]) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

export function useSetBudget() {
  return useBudgetMutation(({ categoryId, amount }: { categoryId: string; amount: string }) =>
    api<void>(`/budgets/${categoryId}`, { method: "PUT", json: { amount } }),
  );
}

export function useDeleteBudget() {
  return useBudgetMutation((categoryId: string) => api<void>(`/budgets/${categoryId}`, { method: "DELETE" }));
}

// ------------------------------------------------------------- objetivos

export function useGoals() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["goals", ws], queryFn: () => api<GoalsData>("/goals") });
}

/** Toda mutação de objetivo devolve a visão completa atualizada. */
export function useGoalAction<TInput>(fn: (input: TInput) => Promise<GoalsData | void>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (data) qc.setQueryData(["goals", ws], data);
      else qc.invalidateQueries({ queryKey: ["goals", ws] });
      qc.invalidateQueries({ queryKey: ["reserve", ws] }); // objetivo guardado na reserva
    },
  });
}

// ------------------------------------------------------------- patrimônio e IR

/** Servidor devolveu um cálculo guardado com mais de alguns minutos: ele já está recalculando em
 * segundo plano, então buscamos de novo em instantes para mostrar o valor novo. */
export function refetchWhileCached(data: { cached_at?: string | null } | undefined, maxAgeMs = 4 * 60 * 1000) {
  if (!data?.cached_at) return false;
  return Date.now() - new Date(data.cached_at).getTime() > maxAgeMs ? 6000 : false;
}

export function useWealth() {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["wealth", ws],
    queryFn: () => api<WealthData>("/wealth"),
    refetchInterval: (q) => refetchWhileCached(q.state.data),
  });
}

export function useTaxReport(year: number) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["tax-report", ws, year],
    queryFn: () => api<TaxReport>(`/tax-report${toQuery({ year })}`),
    placeholderData: keepPreviousData,
  });
}

export function useMemberSpending(range: { date_from: string; date_to: string }, enabled: boolean) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["members-spending", ws, range.date_from, range.date_to],
    queryFn: () => api<MemberSpending[]>(`/dashboard/members${toQuery(range)}`),
    enabled,
  });
}

export function useFgtsHolders() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["fgts", ws], queryFn: () => api<FgtsHolder[]>("/fgts") });
}

export function useFgtsAction<TInput>(fn: (input: TInput) => Promise<FgtsHolder[] | void>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (data) qc.setQueryData(["fgts", ws], data);
      else qc.invalidateQueries({ queryKey: ["fgts", ws] });
    },
  });
}

export function useGoodsAction<TInput>(fn: (input: TInput) => Promise<unknown>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({ mutationFn: fn, onSuccess: () => qc.invalidateQueries({ queryKey: ["wealth", ws] }) });
}

export function useAccountBalances() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["account-balances", ws], queryFn: () => api<AccountBalanceView[]>("/accounts/balances") });
}

export function useBalanceAction<TInput>(fn: (input: TInput) => Promise<unknown>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      for (const key of ["account-balances", "wealth"]) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

export function useAskExamples() {
  return useQuery({ queryKey: ["ask-examples"], queryFn: () => api<string[]>("/ask/examples"), staleTime: Infinity });
}

export function useAsk(question: string | null) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["ask", ws, question],
    queryFn: () => api<AskAnswer>(`/ask${toQuery({ q: question ?? "" })}`),
    enabled: !!question,
  });
}

/** Sugestão para o Perguntar: sem números e sem ligação com quem enviou. */
export function useAskFeedback() {
  return useMutation({
    mutationFn: (json: { kind: "not_understood" | "wrong_answer"; question: string; interpretation: string[]; comment?: string | null }) =>
      api<void>("/ask/feedback", { method: "POST", json }),
  });
}

export function useEnvelopes() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["envelopes", ws], queryFn: () => api<EnvelopesData>("/envelopes") });
}

function useEnvelopeMutation<TInput>(fn: (input: TInput) => Promise<EnvelopesData | void>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (data) qc.setQueryData(["envelopes", ws], data);
      // Guardar/retirar mexe no mês; regras por categoria mexem nos lançamentos.
      for (const key of ["envelopes", "transactions", "dashboard", "reports", "review", "wealth", "projection", "budgets"]) {
        qc.invalidateQueries({ queryKey: [key, ws] });
      }
    },
  });
}

export function useSaveEnvelope() {
  return useEnvelopeMutation(({ id, ...json }: EnvelopeInput & { id?: string }) =>
    api<EnvelopesData>(id ? `/envelopes/${id}` : "/envelopes", { method: id ? "PATCH" : "POST", json }),
  );
}

export function useEnvelopeMove() {
  return useEnvelopeMutation(
    ({ id, action, moveId, amount, date, note }: {
      id: string; action: "deposit" | "withdraw"; moveId?: string; amount: string; date: string; note?: string;
    }) =>
      moveId
        ? api<EnvelopesData>(`/envelopes/${id}/moves/${moveId}`, { method: "PATCH", json: { amount, date, note: note || null } })
        : api<EnvelopesData>(`/envelopes/${id}/${action}`, { method: "POST", json: { amount, date, note: note || null } }),
  );
}

export function useDeleteEnvelopeMove() {
  return useEnvelopeMutation(({ id, moveId }: { id: string; moveId: string }) =>
    api<EnvelopesData>(`/envelopes/${id}/moves/${moveId}`, { method: "DELETE" }),
  );
}

export function useArchiveEnvelope() {
  return useEnvelopeMutation((id: string) => api<void>(`/envelopes/${id}`, { method: "DELETE" }));
}

/** Excluir de vez: apaga o que foi guardado/retirado; os gastos que ela pagou voltam ao normal. */
export function usePurgeEnvelope() {
  return useEnvelopeMutation((id: string) => api<void>(`/envelopes/${id}?purge=true`, { method: "DELETE" }));
}

export function useSetTransactionEnvelope() {
  return useEnvelopeMutation(({ id, envelope_id, auto }: { id: string; envelope_id: string | null; auto?: boolean }) =>
    api<void>(`/transactions/${id}/envelope`, { method: "PUT", json: { envelope_id, auto: !!auto } }).then(() => undefined),
  );
}

// ------------------------------------------------------------- Open Finance (Meu Pluggy)

/** Tudo o que muda quando lançamentos novos chegam do banco. */
export const SYNC_KEYS = ["transactions", "dashboard", "reports", "review", "wealth", "projection", "budgets",
  "cards", "accounts", "account-balances", "imports", "envelopes", "calendar", "month-close", "report", "members-spending", "anomalies"];

export function useOpenFinance() {
  const ws = useWorkspaceKey();
  return useQuery({ queryKey: ["openfinance", ws], queryFn: () => api<OpenFinance>("/openfinance") });
}

function useOpenFinanceMutation<TInput>(fn: (input: TInput) => Promise<OpenFinance | void>) {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (data) qc.setQueryData(["openfinance", ws], data);
      else qc.invalidateQueries({ queryKey: ["openfinance", ws] });
      qc.invalidateQueries({ queryKey: ["accounts", ws] });
    },
  });
}

export function useSaveOpenFinanceCredentials() {
  return useOpenFinanceMutation((json: { client_id: string; client_secret: string; secret_expires_on?: string | null }) =>
    api<OpenFinance>("/openfinance/credentials", { method: "PUT", json }),
  );
}

export function useSetSecretExpiry() {
  return useOpenFinanceMutation((secret_expires_on: string) =>
    api<OpenFinance>("/openfinance/secret-expiry", { method: "PUT", json: { secret_expires_on } }),
  );
}

export function useDisconnectOpenFinance() {
  return useOpenFinanceMutation<void>(() => api<void>("/openfinance", { method: "DELETE" }));
}

export function useAddOpenFinanceItem() {
  return useOpenFinanceMutation((item_id: string) =>
    api<OpenFinance>("/openfinance/items", { method: "POST", json: { item_id } }),
  );
}

export function useRemoveOpenFinanceItem() {
  return useOpenFinanceMutation((itemId: string) =>
    api<OpenFinance>(`/openfinance/items/${encodeURIComponent(itemId)}`, { method: "DELETE" }),
  );
}

export function useLinkOpenFinanceAccount() {
  return useOpenFinanceMutation(({ id, ...json }: { id: string; account_id?: string | null; create?: boolean; ignored?: boolean }) =>
    api<OpenFinance>(`/openfinance/accounts/${id}`, { method: "PUT", json }),
  );
}

export function useSyncOpenFinance() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (auto: boolean) => api<OpenFinanceSync>(`/openfinance/sync?auto=${auto}`, { method: "POST" }),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["openfinance", ws] });
      if (data.imported > 0) for (const key of SYNC_KEYS) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

// ------------------------------------------------------------- aplicações e resgates

export function useInvestmentFlows(months: number) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["investment-flows", ws, months],
    queryFn: () => api<InvestmentFlows>(`/investments/flows?months=${months}`),
  });
}

export function useInvestmentFlowCandidates(enabled: boolean) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["investment-flows", ws, "candidates"],
    queryFn: () => api<InvestmentFlowCandidate[]>("/investments/flows/candidates"),
    enabled,
  });
}

/** Converte lançamentos antigos para Investimento: mudam os totais do mês, então recarrega tudo do espaço. */
export function useConvertToInvestment() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (ids: string[]) => api<{ converted: number }>("/investments/flows/convert", { method: "POST", json: { ids } }),
    onSuccess: () => {
      for (const key of ["investment-flows", ...SYNC_KEYS]) qc.invalidateQueries({ queryKey: [key, ws] });
    },
  });
}

/** Selic e CDI de agora (Banco Central), para simulações de rendimento. */
export function useRates() {
  return useQuery({
    queryKey: ["rates"],
    queryFn: () => api<{ selic: string; cdi: string; source: "bcb" | "fallback" }>("/rates"),
    staleTime: 6 * 60 * 60 * 1000,
  });
}
