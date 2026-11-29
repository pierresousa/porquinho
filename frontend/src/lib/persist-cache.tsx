"use client";

import { dehydrate, hydrate, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { useAuth } from "@/lib/auth-context";
import { STORAGE_KEY, clearPersistedCache } from "@/lib/cache-storage";

/**
 * Guarda no aparelho o último resultado das telas principais (patrimônio, investimentos,
 * dashboard…). Ao abrir o app, elas aparecem na hora com esses valores enquanto os novos chegam
 * — inclusive quando a API do Render está "acordando". Fica só neste navegador, é de um usuário
 * só e é apagado ao sair da conta.
 */
const MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;
const PERSISTED = new Set([
  "wealth", "stocks", "crypto", "dashboard", "accounts", "categories", "cards", "calendar", "review",
  "budgets", "goals", "financings", "reserve", "month-close",
]);

export function CachePersistence() {
  const queryClient = useQueryClient();
  const { status, user } = useAuth();
  const userId = user?.id;

  useEffect(() => {
    if (status !== "authenticated" || !userId) return;
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const saved = JSON.parse(raw) as { user: string; at: number; state: unknown };
        if (saved.user === userId && Date.now() - saved.at < MAX_AGE_MS) {
          hydrate(queryClient, saved.state as Parameters<typeof hydrate>[1]);
        } else {
          clearPersistedCache();
        }
      }
    } catch {
      clearPersistedCache();
    }

    let timer: ReturnType<typeof setTimeout> | undefined;
    const save = () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        try {
          const state = dehydrate(queryClient, {
            shouldDehydrateQuery: (q) => q.state.status === "success" && PERSISTED.has(String(q.queryKey[0])),
          });
          localStorage.setItem(STORAGE_KEY, JSON.stringify({ user: userId, at: Date.now(), state }));
        } catch {
          // cota cheia ou indisponível: segue sem guardar
        }
      }, 1500);
    };
    const unsubscribe = queryClient.getQueryCache().subscribe((event) => {
      if (event.type === "updated" && event.action.type === "success") save();
    });
    return () => {
      unsubscribe();
      clearTimeout(timer);
    };
  }, [queryClient, status, userId]);

  return null;
}
