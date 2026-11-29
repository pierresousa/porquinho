export const STORAGE_KEY = "porquinho:cache:v1";

/** Apaga do aparelho os últimos resultados guardados (ao sair da conta). */
export function clearPersistedCache() {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // navegador sem localStorage (modo privado restrito): nada a limpar
  }
}
