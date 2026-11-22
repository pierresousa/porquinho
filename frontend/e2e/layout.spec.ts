import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

/** Dados parecidos com os reais (descrições longas, 12 meses, regras aprendidas) para pegar estouros de layout. */
async function seed(request: APIRequestContext, email: string) {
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
}

async function noHorizontalScroll(page: Page, where: string) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow, `${where} está mais larga que a tela`).toBeLessThanOrEqual(0);
}

test("telas cheias de dados cabem no celular", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  await seed(page.request, `layout-${testInfo.project.name}-${Date.now()}@porquinho.com.br`);

  await page.goto("/relatorios");
  await expect(page.getByRole("heading", { name: "Gastos por categoria" })).toBeVisible();
  for (const summary of await page.locator("summary").all()) await summary.click();
  await noHorizontalScroll(page, "Relatórios");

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
    await noHorizontalScroll(page, `Investimentos/${tab}`);
  }
});
