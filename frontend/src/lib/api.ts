import type { TokenResponse } from "./types";

const API_PREFIX = "/api/v1";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
    public readonly detail?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// O access token vive só em memória (nunca em localStorage): some ao fechar a aba
// e é recuperado pelo cookie httpOnly de refresh.
let accessToken: string | null = null;
let workspaceId: string | null = null;
let refreshInFlight: Promise<TokenResponse | null> | null = null;
const expiredListeners = new Set<() => void>();

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function setWorkspaceId(id: string | null) {
  workspaceId = id;
}

export function clearSession() {
  accessToken = null;
  workspaceId = null;
}

export function onSessionExpired(listener: () => void): () => void {
  expiredListeners.add(listener);
  return () => {
    expiredListeners.delete(listener);
  };
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

async function doRefresh(): Promise<TokenResponse | null> {
  // Duas tentativas: se outra aba acabou de renovar, o servidor responde 401
  // sem apagar o cookie; na segunda tentativa o navegador já envia o cookie novo.
  for (let attempt = 0; attempt < 2; attempt++) {
    const res = await fetch(`${API_PREFIX}/auth/refresh`, {
      method: "POST",
      credentials: "include",
    });
    if (res.ok) {
      const data = (await res.json()) as TokenResponse;
      accessToken = data.access_token;
      return data;
    }
    if (res.status !== 401) break;
    await sleep(400);
  }
  accessToken = null;
  return null;
}

/** Renova a sessão. Chamadas simultâneas compartilham a mesma requisição. */
export function refreshSession(): Promise<TokenResponse | null> {
  if (!refreshInFlight) {
    refreshInFlight = doRefresh().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

/** Extrai a mensagem das validações do FastAPI/Pydantic (regras próprias vêm em português). */
function validationMessage(detail: unknown): string {
  if (Array.isArray(detail)) {
    const first = detail[0] as { msg?: unknown } | undefined;
    if (first && typeof first.msg === "string" && first.msg.startsWith("Value error, ")) {
      return first.msg.slice("Value error, ".length);
    }
  }
  return "Verifique os dados informados.";
}

/** Monta a query string ignorando valores vazios. */
export function toQuery(params: object): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "" || value === false) continue;
    search.set(key, String(value));
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

async function toApiError(res: Response): Promise<ApiError> {
  let detail: unknown;
  try {
    detail = (await res.json())?.detail;
  } catch {
    detail = undefined;
  }
  let message: string;
  if (typeof detail === "string") message = detail;
  else if (res.status === 422) message = validationMessage(detail);
  else if (res.status >= 500) message = "O servidor teve um problema. Tente novamente em instantes.";
  else message = "Não foi possível concluir a operação.";
  return new ApiError(res.status, message, detail);
}

type ApiOptions = Omit<RequestInit, "body"> & {
  json?: unknown;
  body?: BodyInit;
  /** false = não envia token nem workspace e não tenta renovar a sessão. */
  auth?: boolean;
};

export async function api<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { json, auth = true, headers, body, ...rest } = options;

  const send = () => {
    const h = new Headers(headers);
    if (json !== undefined) h.set("Content-Type", "application/json");
    if (auth && accessToken) h.set("Authorization", `Bearer ${accessToken}`);
    if (auth && workspaceId) h.set("X-Workspace-Id", workspaceId);
    return fetch(`${API_PREFIX}${path}`, {
      ...rest,
      headers: h,
      body: json !== undefined ? JSON.stringify(json) : body,
      credentials: "include",
    });
  };

  let res: Response;
  try {
    res = await send();
  } catch {
    throw new ApiError(0, "Sem conexão com o servidor. Verifique sua internet.");
  }

  if (res.status === 401 && auth) {
    const renewed = await refreshSession();
    if (!renewed) {
      expiredListeners.forEach((listener) => listener());
      throw new ApiError(401, "Sua sessão expirou. Entre novamente.");
    }
    res = await send();
  }

  if (!res.ok) throw await toApiError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** Baixa um arquivo da API (com a sessão do usuário) e dispara o download no navegador. */
export async function downloadFile(path: string, fallbackName: string): Promise<void> {
  const send = () => {
    const h = new Headers();
    if (accessToken) h.set("Authorization", `Bearer ${accessToken}`);
    if (workspaceId) h.set("X-Workspace-Id", workspaceId);
    return fetch(`${API_PREFIX}${path}`, { headers: h, credentials: "include" });
  };
  let res = await send();
  if (res.status === 401 && (await refreshSession())) res = await send();
  if (!res.ok) throw await toApiError(res);
  const disposition = res.headers.get("content-disposition") ?? "";
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName;
  const url = URL.createObjectURL(await res.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Avisa o servidor de um erro na tela (aparece no log do Render e no Sentry, se ativo). Nunca lança. */
export function reportClientError(error: Error & { digest?: string }): void {
  try {
    void fetch(`${API_PREFIX}/client-errors`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      keepalive: true,
      body: JSON.stringify({
        message: `${error.name}: ${error.message}`.slice(0, 500),
        digest: error.digest ?? null,
        path: window.location.pathname.slice(0, 200),
        stack: error.stack?.slice(0, 4000) ?? null,
      }),
    }).catch(() => undefined);
  } catch {
    /* sem rede: ignora */
  }
}
