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
