"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import {
  api,
  clearSession,
  onSessionExpired,
  refreshSession,
  setAccessToken,
  setWorkspaceId,
} from "./api";
import { clearPersistedCache } from "./cache-storage";
import type { Me, TokenResponse, User, Workspace } from "./types";

type Status = "loading" | "authenticated" | "unauthenticated";

interface AuthContextValue {
  status: Status;
  user: User | null;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  setActiveWorkspace: (id: string) => void;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  /** Entra com tokens já emitidos (ex.: após redefinir a senha). */
  signInWithToken: (accessToken: string) => Promise<void>;
  logout: () => Promise<void>;
  reload: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const WORKSPACE_KEY = "porquinho:workspace";

function readStoredWorkspace(): string | null {
  try {
    return window.localStorage.getItem(WORKSPACE_KEY);
  } catch {
    return null;
  }
}

function storeWorkspace(id: string) {
  try {
    window.localStorage.setItem(WORKSPACE_KEY, id);
  } catch {
    /* modo privado / storage indisponível: só não lembra a escolha */
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>("loading");
  const [me, setMe] = useState<Me | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const applyMe = useCallback((data: Me) => {
    const stored = readStoredWorkspace();
    const personal = data.workspaces.find((w) => w.type === "personal") ?? data.workspaces[0];
    const chosen = data.workspaces.find((w) => w.id === stored) ?? personal ?? null;
    setMe(data);
    setActiveId(chosen?.id ?? null);
    setWorkspaceId(chosen?.id ?? null);
    setStatus("authenticated");
  }, []);

  const reload = useCallback(async () => {
    applyMe(await api<Me>("/auth/me"));
  }, [applyMe]);

  const resetToLoggedOut = useCallback(() => {
    clearSession();
    queryClient.clear(); // não deixa dados de um usuário para o próximo
    clearPersistedCache();
    setMe(null);
    setActiveId(null);
    setStatus("unauthenticated");
  }, [queryClient]);

  // Ao abrir o app: tenta recuperar a sessão pelo cookie de refresh.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const session = await refreshSession();
      if (cancelled) return;
      if (!session) {
        setStatus("unauthenticated");
        return;
      }
      try {
        const data = await api<Me>("/auth/me");
        if (!cancelled) applyMe(data);
      } catch {
        if (!cancelled) resetToLoggedOut();
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [applyMe, resetToLoggedOut]);

  useEffect(() => onSessionExpired(resetToLoggedOut), [resetToLoggedOut]);

  const login = useCallback(
    async (email: string, password: string) => {
      const tokens = await api<TokenResponse>("/auth/login", {
        method: "POST",
        json: { email, password },
        auth: false,
      });
      setAccessToken(tokens.access_token);
      await reload();
    },
    [reload],
  );

  const register = useCallback(
    async (name: string, email: string, password: string) => {
      const tokens = await api<TokenResponse>("/auth/register", {
        method: "POST",
        json: { name, email, password },
        auth: false,
      });
      setAccessToken(tokens.access_token);
      await reload();
    },
    [reload],
  );

  const signInWithToken = useCallback(
    async (accessToken: string) => {
      setAccessToken(accessToken);
      await reload();
    },
    [reload],
  );

  const logout = useCallback(async () => {
    try {
      await api<void>("/auth/logout", { method: "POST", auth: false });
    } catch {
      /* mesmo se a API falhar, encerra a sessão local */
    }
    resetToLoggedOut();
  }, [resetToLoggedOut]);

  const setActiveWorkspace = useCallback((id: string) => {
    setActiveId(id);
    setWorkspaceId(id);
    storeWorkspace(id);
  }, []);

  const value = useMemo<AuthContextValue>(() => {
    const workspaces = me?.workspaces ?? [];
    return {
      status,
      user: me?.user ?? null,
      workspaces,
      activeWorkspace: workspaces.find((w) => w.id === activeId) ?? null,
      setActiveWorkspace,
      login,
      register,
      signInWithToken,
      logout,
      reload,
    };
  }, [status, me, activeId, setActiveWorkspace, login, register, signInWithToken, logout, reload]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth precisa estar dentro de <AuthProvider>");
  return ctx;
}

export function workspaceLabel(workspace: Workspace): string {
  return workspace.type === "personal" ? "Pessoal" : workspace.name;
}
