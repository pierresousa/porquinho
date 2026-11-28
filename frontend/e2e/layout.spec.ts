import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

/** Dados parecidos com os reais (descrições longas, 12 meses, regras aprendidas) para pegar estouros de layout. */
async function seed(request: APIRequestContext, email: string) {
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

async function noHorizontalScroll(page: Page, where: string) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow, `${where} está mais larga que a tela`).toBeLessThanOrEqual(0);
}

test("telas cheias de dados cabem no celular", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  const splitId = await seed(page.request, `layout-${testInfo.project.name}-${Date.now()}@porquinho.com.br`);

  await page.goto("/relatorios");
  await expect(page.getByRole("heading", { name: "Gastos por categoria" })).toBeVisible();
  for (const summary of await page.locator("summary").all()) await summary.click();
  await noHorizontalScroll(page, "Relatórios");

  // No celular: Relatórios na barra de baixo; o resto no menu "Mais".
  if (testInfo.project.name === "celular") {
    await page.goto("/dashboard");
    const bar = page.getByRole("navigation", { name: "Principal" });
    await bar.getByRole("link", { name: "Relatórios" }).click();
    await expect(page).toHaveURL(/\/relatorios/);
    await bar.getByRole("button", { name: "Mais" }).click();
    await page.getByRole("dialog").getByRole("link", { name: /Divisões/ }).click();
    await expect(page).toHaveURL(/\/divisoes/);
    await expect(bar.getByRole("button", { name: "Divisões" })).toBeVisible();
  }

  await page.goto(`/divisoes/${splitId}`);
  await expect(page.getByRole("heading", { name: "Quem paga quem" })).toBeVisible();
  await expect(page.getByText("paga", { exact: false }).first()).toBeVisible();
  await noHorizontalScroll(page, "Divisão");

  await page.goto("/configuracoes");
  await expect(page.getByRole("heading", { name: "Configurações" })).toBeVisible();
  await expect(page.getByText("Regras aprendidas")).toBeVisible();
  await noHorizontalScroll(page, "Configurações");

  for (const [path, heading] of [
    ["/dashboard", "Olá, Layout"],
    ["/transacoes", "Transações"],
    ["/planejamento", "Planejamento"],
    ["/investimentos", "Investimentos"],
  ]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: heading })).toBeVisible();
    await noHorizontalScroll(page, path);
  }
  for (const tab of ["Ações", "Cripto"]) {
    await page.getByRole("tab", { name: tab }).click();
    await page.waitForTimeout(1500);
    await noHorizontalScroll(page, `Investimentos/${tab}`);
  }
  await page.getByRole("tab", { name: "Ações" }).click();
  await page.getByRole("radio", { name: "IR" }).click();
  await expect(page.getByRole("heading", { name: "Imposto de renda mês a mês" })).toBeVisible();
  await noHorizontalScroll(page, "Investimentos/Ações/IR");
});

test("página inicial e páginas legais cabem no celular", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: "Seu extrato vira um plano." })).toBeVisible();
  await noHorizontalScroll(page, "Início");
  await page.getByRole("link", { name: "Ler a política de privacidade" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Política de privacidade" })).toBeVisible();
  await noHorizontalScroll(page, "Privacidade");
  await page.goto("/termos");
  await expect(page.getByRole("heading", { level: 1, name: "Termos de uso" })).toBeVisible();
  await noHorizontalScroll(page, "Termos");
});
