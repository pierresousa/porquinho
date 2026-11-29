/**
 * Independência financeira (tudo em valores de hoje, descontada a inflação):
 * - patrimônio-alvo = custo de vida anual ÷ taxa de retirada (4% a.a. → 25 vezes o custo anual);
 * - juros reais mensais r = (1 + anual)^(1/12) − 1;
 * - meses até o alvo, aportando C por mês a partir de P0: n = ln((A·r + C) / (P0·r + C)) / ln(1 + r);
 * - aporte para chegar em N meses: C = (A − P0·(1+r)^N) · r / ((1+r)^N − 1).
 */
export interface IndependenceInput {
  monthlyCost: number; // custo de vida mensal a cobrir
  invested: number; // patrimônio que já rende
  monthlyContribution: number;
  realReturn: number; // juros reais ao ano (0,04 = 4%)
  withdrawalRate: number; // retirada segura ao ano (0,04 = 4%)
  targetYears: number; // em quantos anos quer chegar
}

export interface IndependenceResult {
  target: number;
  passiveIncomeToday: number; // renda mensal que o patrimônio atual já paga
  progress: number; // 0–1
  monthsToTarget: number | null; // null = nunca, com esse aporte
  contributionForTarget: number; // aporte mensal para chegar em targetYears
  path: { year: number; value: number }[];
}

const MAX_MONTHS = 100 * 12;

export function monthlyRate(annual: number): number {
  return Math.pow(1 + annual, 1 / 12) - 1;
}

export function monthsToReach(start: number, contribution: number, target: number, r: number): number | null {
  if (start >= target) return 0;
  if (r === 0) return contribution > 0 ? Math.ceil((target - start) / contribution) : null;
  const num = target * r + contribution;
  const den = start * r + contribution;
  if (den <= 0) return null;
  const n = Math.log(num / den) / Math.log(1 + r);
  return Number.isFinite(n) && n <= MAX_MONTHS ? Math.ceil(n) : null;
}

export function contributionNeeded(start: number, target: number, months: number, r: number): number {
  if (months <= 0) return Math.max(0, target - start);
  if (r === 0) return Math.max(0, (target - start) / months);
  const growth = Math.pow(1 + r, months);
  return Math.max(0, ((target - start * growth) * r) / (growth - 1));
}

export function simulate(input: IndependenceInput): IndependenceResult {
  const r = monthlyRate(input.realReturn);
  const target = input.withdrawalRate > 0 ? (input.monthlyCost * 12) / input.withdrawalRate : 0;
  const months = monthsToReach(input.invested, input.monthlyContribution, target, r);
  const horizon = Math.min(60, Math.max(input.targetYears, months !== null ? Math.ceil(months / 12) : 30) + 2);
  const path = [];
  let value = input.invested;
  for (let year = 0; year <= horizon; year++) {
    path.push({ year, value });
    for (let m = 0; m < 12; m++) value = value * (1 + r) + input.monthlyContribution;
  }
  return {
    target,
    passiveIncomeToday: (input.invested * input.withdrawalRate) / 12,
    progress: target > 0 ? Math.min(1, input.invested / target) : 0,
    monthsToTarget: months,
    contributionForTarget: contributionNeeded(input.invested, target, input.targetYears * 12, r),
    path,
  };
}
