/**
 * À vista ou parcelado? Quanto vale cada opção em dinheiro de hoje.
 *
 * Parcelado: em vez de pagar à vista, o dinheiro fica aplicado e cada parcela sai dele no mês
 * dela. Para cada parcela calculamos quanto é preciso separar HOJE para, rendendo até a data da
 * parcela e descontado o IR sobre o rendimento, chegar exatamente no valor dela. A soma disso é o
 * custo do parcelado em dinheiro de hoje; comparamos com o preço à vista.
 *
 * IR: tabela regressiva da renda fixa (CDB, Tesouro, fundos DI) pelo tempo que cada parcela ficou
 * aplicada; ou isento (LCI, LCA, poupança). Meses contados como 30 dias.
 */

export type TaxMode = "regressive" | "exempt";

export interface CashVsInstallmentsInput {
  cashPrice: number; // preço à vista
  installments: number; // quantidade de parcelas
  installmentValue: number; // valor de cada parcela
  firstDueMonths: 0 | 1; // 1ª parcela hoje (0) ou daqui a 1 mês (1)
  annualRatePct: number; // rendimento bruto ao ano (ex.: 100% do CDI)
  tax: TaxMode;
}

export interface InstallmentRow {
  number: number;
  month: number; // meses a partir de hoje
  value: number;
  irPct: number;
  setAsideToday: number; // quanto separar hoje para pagar esta parcela
}

export interface CashVsInstallmentsResult {
  totalInstallments: number; // soma das parcelas
  installmentsToday: number; // custo do parcelado em dinheiro de hoje
  advantage: number; // > 0: parcelado vale mais; < 0: à vista vale mais (em dinheiro de hoje)
  best: "installments" | "cash" | "tie";
  leftoverAtEnd: number; // o que sobra, aplicado, no fim das parcelas (já sem IR) se escolher o melhor
  breakEvenCash: number; // à vista só compensa abaixo deste preço
  impliedMonthlyRatePct: number | null; // juros embutidos no parcelado (a.m.), comparado ao à vista
  netAnnualRatePct: number; // rendimento depois do IR, para o prazo médio das parcelas
  rows: InstallmentRow[];
}

/** IR regressivo da renda fixa pelo número de dias aplicado. */
export function irRate(days: number, tax: TaxMode): number {
  if (tax === "exempt" || days <= 0) return 0;
  if (days <= 180) return 0.225;
  if (days <= 360) return 0.2;
  if (days <= 720) return 0.175;
  return 0.15;
}

function monthlyRate(annualPct: number): number {
  return Math.pow(1 + annualPct / 100, 1 / 12) - 1;
}

/** Valor líquido (depois do IR) de 1 real aplicado por ``months`` meses. */
function afterTaxGrowth(months: number, r: number, tax: TaxMode): number {
  const gross = Math.pow(1 + r, months) - 1;
  return 1 + gross * (1 - irRate(months * 30, tax));
}

/** Taxa mensal que iguala o à vista às parcelas (bisseção). Null se não houver juros a achar. */
function impliedRate(input: CashVsInstallmentsInput): number | null {
  const { cashPrice, installments, installmentValue, firstDueMonths } = input;
  const total = installments * installmentValue;
  if (cashPrice <= 0 || installments <= 0 || Math.abs(total - cashPrice) < 0.005) return 0;
  const pv = (i: number) => {
    let s = 0;
    for (let k = 0; k < installments; k++) s += installmentValue / Math.pow(1 + i, firstDueMonths + k);
    return s;
  };
  let lo = -0.99, hi = 1;
  if ((pv(lo) - cashPrice) * (pv(hi) - cashPrice) > 0) return null;
  for (let n = 0; n < 200; n++) {
    const mid = (lo + hi) / 2;
    if (pv(mid) > cashPrice) lo = mid;
    else hi = mid;
  }
  return ((lo + hi) / 2) * 100;
}

export function compareCashVsInstallments(input: CashVsInstallmentsInput): CashVsInstallmentsResult {
  const r = monthlyRate(input.annualRatePct);
  const rows: InstallmentRow[] = [];
  for (let k = 0; k < input.installments; k++) {
    const month = input.firstDueMonths + k;
    const growth = afterTaxGrowth(month, r, input.tax);
    rows.push({
      number: k + 1,
      month,
      value: input.installmentValue,
      irPct: irRate(month * 30, input.tax) * 100,
      setAsideToday: input.installmentValue / growth,
    });
  }
  const installmentsToday = rows.reduce((s, x) => s + x.setAsideToday, 0);
  const advantage = input.cashPrice - installmentsToday;
  const lastMonth = rows.length ? rows[rows.length - 1].month : 0;
  const best = Math.abs(advantage) < 0.5 ? "tie" : advantage > 0 ? "installments" : "cash";
  const avgMonths = rows.length ? rows.reduce((s, x) => s + x.month, 0) / rows.length : 0;
  const netAnnual = (Math.pow(1 + r, 12) - 1) * (1 - irRate(Math.max(1, avgMonths) * 30, input.tax)) * 100;
  return {
    totalInstallments: input.installments * input.installmentValue,
    installmentsToday,
    advantage,
    best,
    leftoverAtEnd: Math.abs(advantage) * afterTaxGrowth(lastMonth, r, input.tax),
    breakEvenCash: installmentsToday,
    impliedMonthlyRatePct: impliedRate(input),
    netAnnualRatePct: netAnnual,
    rows,
  };
}
