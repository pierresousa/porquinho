import type { AccountType, Institution, TransactionKind } from "./types";

export const ACCOUNT_TYPE_LABEL: Record<AccountType, string> = {
  checking: "Conta corrente",
  credit_card: "Cartão de crédito",
  cash: "Dinheiro",
};

export const INSTITUTION_LABEL: Record<Institution, string> = {
  nubank: "Nubank",
  itau: "Itaú",
  inter: "Inter",
  other: "Outro",
};

export const KIND_LABEL: Record<TransactionKind, string> = {
  expense: "Despesa",
  income: "Ganho",
  refund: "Estorno / reembolso",
  transfer: "Transferência",
  card_payment: "Pagamento de fatura",
};
