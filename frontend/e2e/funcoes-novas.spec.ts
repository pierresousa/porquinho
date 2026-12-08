import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

/**
 * Funções novas, pela tela (no celular e no computador). Cada bloco já teve um defeito que os testes
 * do servidor não pegavam, como o "Mostrar mais" que quebrava depois de 200 lançamentos.
 */

type Headers = Record<string, string>;

async function post(request: APIRequestContext, url: string, headers: Headers, data: unknown) {
  const resp = await request.post(url, { headers, data });
  expect(resp.ok(), `${url}: ${resp.status()} ${await resp.text()}`).toBeTruthy();
  return resp.json();
}

async function choose(page: Page, name: string) {
  await page.getByRole("radio", { name, exact: true }).or(page.getByRole("button", { name, exact: true })).first().click();
}

test("extrato longo, Perguntar, investimento, caixinha, conta do grupo e Open Finance", async ({ page }, testInfo) => {
  test.setTimeout(300_000);
  const request = page.request;
  const email = `novas-${testInfo.project.name}-${Date.now()}@porquinho.com.br`;
  const reg = await post(request, "/api/v1/auth/register", {}, { name: "Funções Novas", email, password: "senha-forte-123" });
  const headers = { Authorization: `Bearer ${reg.access_token}` };
  const today = new Date().toISOString().slice(0, 10);

  const account = await post(request, "/api/v1/accounts", headers, { name: "Conta principal", type: "checking" });
  const categories = (await (await request.get("/api/v1/categories", { headers })).json()) as { id: string; name: string }[];
  const transporte = categories.find((c) => c.name === "Transporte")!.id;

  // 230 lançamentos no mês + 2 de transporte (posto e Uber) + 1 numa conta do grupo.
  const tx = (data: Record<string, unknown>, h: Headers = headers) =>
    post(request, "/api/v1/transactions", h, { account_id: account.id, date: today, kind: "expense", ...data });
  for (let i = 0; i < 230; i += 10) {
    await Promise.all(Array.from({ length: 10 }, (_, k) => tx({ description: `Compra ${i + k}`, amount: "-1.00" })));
  }
  await tx({ description: "POSTO SHELL", amount: "-200.00", category_id: transporte });
  await tx({ description: "UBER *TRIP", amount: "-300.00", category_id: transporte });

  const group = await post(request, "/api/v1/workspaces", headers, { name: "Família E2E" });
  const inGroup = { ...headers, "X-Workspace-Id": group.id };
  const groupAccount = await post(request, "/api/v1/accounts", inGroup, { name: "Conta da casa", type: "checking" });
  await tx({ account_id: groupAccount.id, description: "Conta de luz", amount: "-150.00" }, inGroup);

  // Extrato: "Mostrar mais" de 50 em 50 até o fim (antes, quebrava passando de 200).
  await page.goto("/transacoes");
  await expect(page.getByText("50 de 233 lançamentos")).toBeVisible();
  for (const shown of [100, 150, 200, 233]) {
    await page.getByRole("button", { name: "Mostrar mais" }).click();
    await expect(page.getByText(`${shown} de 233 lançamentos`)).toBeVisible();
  }
  await expect(page.getByRole("button", { name: "Mostrar mais" })).toHaveCount(0);
  // A conta do grupo em que sou titular aparece no Pessoal, com a origem.
  // (o computador mostra uma tabela e o celular uma lista: vale a que estiver visível)
  await expect(page.locator("text=/Conta da casa \\(Família E2E\\)/ >> visible=true").first()).toBeVisible();

  // Investimento: fica fora dos ganhos e despesas e aparece como "Aplicação".
  await page.getByRole("button", { name: "Nova" }).click();
  await choose(page, "Outro");
  await page.locator("#tx-other-kind").selectOption("investment");
  await page.locator("#tx-investment-action").selectOption("application");
  await page.locator("#tx-amount").fill("1000,00");
  await page.locator("#tx-description").fill("Aplicação CDB E2E");
  await page.getByRole("button", { name: "Adicionar", exact: true }).click();
  await expect(page.locator("text=Aplicação CDB E2E >> visible=true").first()).toBeVisible();

  // Perguntar: "carro" é o posto, não o Uber.
  await page.goto("/perguntar");
  await page.locator("#ask-input").fill("quanto gastei com carro este mês");
  await page.locator("main").getByRole("button", { name: "Perguntar", exact: true }).click();
  const answer = page.locator("main");
  await expect(answer.getByText(/R\$ 200,00/).first()).toBeVisible();
  await expect(answer.getByText(/R\$ 500,00/)).toHaveCount(0);

  // Caixinha: excluir de vez.
  const env = await post(request, "/api/v1/envelopes", headers, { name: "Caixinha por engano E2E", category_ids: [] });
  const envId = env.envelopes.find((e: { name: string }) => e.name === "Caixinha por engano E2E").id;
  await post(request, `/api/v1/envelopes/${envId}/deposit`, headers, { amount: "50.00" });
  await page.goto("/planejamento?aba=caixinhas");
  await expect(page.getByText("Caixinha por engano E2E")).toBeVisible();
  await page.getByRole("button", { name: "Encerrar ou excluir" }).click();
  await page.getByRole("button", { name: "Excluir de vez" }).click();
  await page.getByRole("button", { name: "Excluir", exact: true }).click();
  await expect(page.getByText("Caixinha por engano E2E")).toHaveCount(0);

  // Configurações: a conta do grupo aparece com a origem; contas pessoais podem ir para o grupo.
  await page.goto("/configuracoes");
  await expect(page.locator("text=Do grupo >> visible=true").first()).toBeVisible();
  await expect(page.locator("text=Mostrar também em um grupo >> visible=true").first()).toBeVisible();

  // À vista ou parcelado: 10x de R$ 100 sem juros contra R$ 1.000 à vista → parcelado (o dinheiro rende).
  await page.goto("/planejamento?aba=simulador");
  await choose(page, "À vista ou parcelado?");
  await page.locator("#cvi-cash").fill("1000,00");
  await page.locator("#cvi-count").fill("10");
  await page.locator("#cvi-each").fill("100,00");
  await expect(page.getByText("Melhor opção")).toBeVisible();
  await expect(page.getByText("Sem juros")).toBeVisible();
  await expect(page.locator("p.text-2xl", { hasText: "Parcelado" })).toBeVisible();

  // Open Finance: a tela abre pelo Importar e mostra o formulário da credencial.
  await page.goto("/importar");
  await page.getByRole("link", { name: /Open Finance/ }).click();
  await expect(page.getByRole("heading", { name: "Open Finance" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Salvar credencial" })).toBeVisible();
});
