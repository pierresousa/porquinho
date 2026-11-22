"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api, toQuery } from "./api";
import { useAuth } from "./auth-context";
import type {
  Account,
  AccountType,
  Category,
  CategoryKind,
  Institution,
  Transaction,
  TransactionFilters,
  TransactionInput,
  TransactionPage,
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
    mutationFn: (input: { name: string; type: AccountType; institution: Institution }) =>
      api<Account>("/accounts", { method: "POST", json: input }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["accounts", ws] }),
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

export function useTransactions(filters: TransactionFilters) {
  const ws = useWorkspaceKey();
  return useQuery({
    queryKey: ["transactions", ws, filters],
    queryFn: () => api<TransactionPage>(`/transactions${toQuery(filters)}`),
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
    onSuccess: () => qc.invalidateQueries({ queryKey: ["transactions", ws] }),
  });
}

export function useDeleteTransaction() {
  const ws = useWorkspaceKey();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/transactions/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["transactions", ws] }),
  });
}
