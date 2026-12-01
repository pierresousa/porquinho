import { expect, type APIRequestContext } from "@playwright/test";

/** Dados parecidos com os reais (descrições longas, 12 meses, regras aprendidas) para pegar estouros de layout. */
export async function seed(request: APIRequestContext, email: string) {
  // O amigo se cadastra primeiro: o cookie de sessão que fica é o do dono dos dados.
  const friend = await request.post("/api/v1/auth/register", {
    data: { name: "Amigo Com Nome Bem Comprido da Silva", email: `amigo-${email}`, password: "senha-forte-123" },
  });
  const friendHeaders = { Authorization: `Bearer ${(await friend.json()).access_token}` };
  const reg = await request.post("/api/v1/auth/register", {
    data: { name: "Layout Teste", email, password: "senha-forte-123" },
  });
  expect(reg.ok()).toBeTruthy();
  const token = (await reg.json()).access_token as string;
  const headers = { Authorization: `Bearer ${token}` };
  // Meta de economia: o resumo do mês escreve o percentual ("meta de 40%").
  await request.patch("/api/v1/workspaces/current", { headers, data: { savings_goal_pct: "40.00" } });
  const account = await (
    await request.post("/api/v1/accounts", { headers, data: { name: "Conta corrente com nome bem comprido", type: "checking" } })
  ).json();
  const categories = (await (await request.get("/api/v1/categories", { headers })).json()) as { id: string; name: string; kind: string }[];
  const expense = categories.filter((c) => c.kind === "expense");
  const salary = categories.find((c) => c.name === "Salário")!;
  const today = new Date();
  for (let m = 0; m < 12; m++) {
    const d = new Date(today.getFullYear(), today.getMonth() - m, 5).toISOString().slice(0, 10);
    await request.post("/api/v1/transactions", {
      headers,
      data: { account_id: account.id, date: d, description: "SALARIO EMPRESA MUITO GRANDE DE TECNOLOGIA LTDA", amount: "8500.00", kind: "income", category_id: salary.id },
    });
    for (let k = 0; k < 3; k++) {
      await request.post("/api/v1/transactions", {
        headers,
        data: {
          account_id: account.id,
          date: d,
          description: `PAGAMENTO PIX ENVIADO PARA ESTABELECIMENTO COMERCIAL COM NOME EXTREMAMENTE LONGO NUMERO ${k}`,
          amount: `-${(120 + k * 37.5).toFixed(2)}`,
          kind: "expense",
          category_id: expense[k].id,
        },
      });
    }
  }
  const aplic = await (
    await request.post("/api/v1/transactions", {
      headers,
      data: { account_id: account.id, date: today.toISOString().slice(0, 10), description: "APLICACAO RDB LIQUIDEZ DIARIA", amount: "-1500.00", kind: "expense" },
    })
  ).json();
  await request.post("/api/v1/investments/reserve/balance", { headers, data: { balance: "12000.00" } });
  await request.post("/api/v1/investments/reserve/link", { headers, data: { transaction_id: aplic.id, as_transfer: true } });
  for (const t of [
    { ticker: "PETR4", asset_type: "acao", side: "buy", date: "2026-02-10", quantity: "200", price: "35.20", fees: "4.90" },
    { ticker: "ITSA4", asset_type: "acao", side: "buy", date: "2026-03-10", quantity: "500", price: "10.10", fees: "0" },
    { ticker: "HGLG11", asset_type: "fii", side: "buy", date: "2026-04-10", quantity: "20", price: "158.00", fees: "0" },
    { ticker: "PETR4", asset_type: "acao", side: "sell", date: "2026-08-10", quantity: "50", price: "38.00", fees: "4.90" },
  ]) {
    await request.post("/api/v1/stocks/trades", { headers, data: t });
  }
  await request.post("/api/v1/stocks/incomes", { headers, data: { ticker: "HGLG11", kind: "rendimento", date: "2026-10-15", amount: "22.00" } });

  // Divisão com um amigo convidado (ele entra só na divisão).
  const split = await (await request.post("/api/v1/splits", { headers, data: { name: "Viagem de fim de ano para a praia com a turma toda" } })).json();
  const invite = await (await request.post(`/api/v1/splits/${split.id}/invites`, { headers })).json();
  await request.post(`/api/v1/split-invites/${invite.token}/accept`, { headers: friendHeaders, data: {} });
  await request.post(`/api/v1/splits/${split.id}/expenses`, { headers, data: { description: "Pousada com café da manhã incluso e vista para o mar", amount: "1840.00" } });
  await request.post(`/api/v1/splits/${split.id}/expenses`, { headers: friendHeaders, data: { description: "Mercado", amount: "312.45" } });
  return split.id as string;
}
