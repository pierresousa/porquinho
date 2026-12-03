import type { AccountType, Institution, TransactionKind } from "./types";

export const ACCOUNT_TYPE_LABEL: Record<AccountType, string> = {
  checking: "Conta corrente",
  credit_card: "Cartão de crédito",
  cash: "Dinheiro",
  envelope: "Caixinhas",
};

export const INSTITUTION_LABEL: Record<Institution, string> = {
  nubank: "Nubank",
  itau: "Itaú",
  inter: "Inter",
  bradesco: "Bradesco",
  bb: "Banco do Brasil",
  santander: "Santander",
  c6: "C6 Bank",
  sicoob: "Sicoob",
  caixa: "Caixa",
  other: "Outro",
};

export const KIND_LABEL: Record<TransactionKind, string> = {
  expense: "Despesa",
  income: "Ganho",
  refund: "Estorno / reembolso",
  transfer: "Transferência",
  card_payment: "Pagamento de fatura",
  fund: "Pago pela caixinha",
};
