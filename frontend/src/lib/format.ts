const brl = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export function formatBRL(value: string | number): string {
  const n = typeof value === "string" ? Number(value) : value;
  return brl.format(Number.isFinite(n) ? n : 0);
}

/** Valor sem sinal, formatado para um campo de texto: 1234.5 → "1.234,50". */
export function formatAmountInput(value: number): string {
  return new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(
    Math.abs(value),
  );
}

/**
 * Lê um valor digitado no padrão brasileiro: "1.234,56", "1234,56", "12,5", "R$ 10".
 * Também aceita ponto decimal ("12.55") quando não há vírgula. Retorna null se inválido.
 */
export function parseAmount(input: string): number | null {
  let s = input.replace(/[^\d.,]/g, "");
  if (!s) return null;
  if (s.includes(",")) {
    s = s.replace(/\./g, "").replace(",", ".");
  } else if ((s.match(/\./g) ?? []).length > 1 || /\.\d{3}$/.test(s)) {
    s = s.replace(/\./g, ""); // "1.234" ou "1.234.567" = milhar
  }
  const n = Number(s);
  return Number.isFinite(n) ? Math.round(n * 100) / 100 : null;
}

function pad(n: number) {
  return String(n).padStart(2, "0");
}

export function toISODate(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function todayISO(): string {
  return toISODate(new Date());
}

/** "2026-11-03" → Date local (sem deslocar o dia por fuso horário). */
export function parseISODate(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function monthRange(month: Date): { from: string; to: string } {
  const first = new Date(month.getFullYear(), month.getMonth(), 1);
  const last = new Date(month.getFullYear(), month.getMonth() + 1, 0);
  return { from: toISODate(first), to: toISODate(last) };
}

export function addMonths(month: Date, delta: number): Date {
  return new Date(month.getFullYear(), month.getMonth() + delta, 1);
}

export function formatMonth(month: Date): string {
  const label = new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric" }).format(month);
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export function formatDayHeader(iso: string): string {
  const label = new Intl.DateTimeFormat("pt-BR", {
    weekday: "long",
    day: "numeric",
    month: "short",
  }).format(parseISODate(iso));
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export function formatShortDate(iso: string): string {
  return new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "2-digit" }).format(
    parseISODate(iso),
  );
}

const compactBRL = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  notation: "compact",
  maximumFractionDigits: 1,
});

export function formatCompactBRL(value: number): string {
  return compactBRL.format(value);
}

export function formatPercent(fraction: number | string | null | undefined, digits = 0): string {
  if (fraction === null || fraction === undefined) return "—";
  const n = typeof fraction === "string" ? Number(fraction) : fraction;
  return `${(n * 100).toFixed(digits).replace(".", ",")}%`;
}

export function formatMonthShort(yyyymm: string): string {
  const [y, m] = yyyymm.split("-").map(Number);
  const label = new Intl.DateTimeFormat("pt-BR", { month: "short" }).format(new Date(y, m - 1, 1));
  return `${label.replace(".", "")}/${String(y).slice(2)}`;
}

const usd = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "USD" });

export function formatUSD(value: string | number): string {
  const n = typeof value === "string" ? Number(value) : value;
  return usd.format(Number.isFinite(n) ? n : 0);
}

export type Currency = "brl" | "usd";

export function formatMoney(value: string | number, currency: Currency): string {
  return currency === "usd" ? formatUSD(value) : formatBRL(value);
}
