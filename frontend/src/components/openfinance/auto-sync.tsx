"use client";

import { useEffect } from "react";

import { useAuth } from "@/lib/auth-context";
import { useSyncOpenFinance } from "@/lib/queries";

function todayBRT(): string {
  return new Date(Date.now() - 3 * 3600 * 1000).toISOString().slice(0, 10);
}

/**
 * Ao abrir o app, busca os lançamentos novos do Open Finance — uma vez por dia e por espaço.
 * O servidor também confere (e não faz nada para quem não conectou o Pluggy).
 */
export function OpenFinanceAutoSync() {
  const { activeWorkspace } = useAuth();
  const sync = useSyncOpenFinance();
  const { mutate } = sync;
  const ws = activeWorkspace?.id;

  useEffect(() => {
    if (!ws) return;
    const key = `porquinho:of-sync:${ws}`;
    const today = todayBRT();
    try {
      if (localStorage.getItem(key) === today) return;
      localStorage.setItem(key, today);
    } catch {
      // sem localStorage: o servidor ainda garante uma vez por dia
    }
    mutate(true);
  }, [ws, mutate]);

  return null;
}
