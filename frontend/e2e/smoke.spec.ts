import { expect, test } from "@playwright/test";

test("cadastro → conta → lançamento → sair", async ({ page }, testInfo) => {
  const email = `e2e-${testInfo.project.name}-${Date.now()}@porquinho.com.br`;

  // Cadastro
  await page.goto("/cadastro");
  await page.getByLabel("Nome").fill("E2E Teste");
  await page.getByLabel("E-mail").fill(email);
  await page.getByLabel("Senha").fill("senha-forte-123");
  await page.getByRole("button", { name: "Criar conta" }).click();
  await expect(page.getByRole("heading", { name: "Olá, E2E" })).toBeVisible();

  // Conta (recarregar a página testa a renovação da sessão pelo cookie)
  await page.goto("/configuracoes");
  await page.locator("#account-name").fill("Conta E2E");
  await page.getByRole("button", { name: "Adicionar conta" }).click();
  await expect(page.locator("main").getByText("Conta E2E", { exact: true })).toBeVisible();

  // Lançamento
  await page.goto("/transacoes");
  await page.getByRole("button", { name: "Nova" }).click();
  await page.locator("#tx-amount").fill("12,50");
  await page.locator("#tx-description").fill("Café E2E");
  await page.getByRole("button", { name: "Adicionar", exact: true }).click();
  await expect(page.locator("text=Café E2E >> visible=true").first()).toBeVisible();

  // Sair
  await page.goto("/configuracoes");
  await page.locator("main").getByRole("button", { name: "Sair", exact: true }).click();
  await expect(page).toHaveURL(/\/login/);
});

test("páginas públicas e cabeçalhos de segurança", async ({ page, request }) => {
  const res = await request.get("/login");
  expect(res.headers()["x-frame-options"]).toBe("DENY");
  expect(res.headers()["content-security-policy"]).toContain("frame-ancestors 'none'");
  const manifest = await request.get("/manifest.webmanifest");
  expect((await manifest.json()).short_name).toBe("Porquinho");

  await page.goto("/rota-que-nao-existe");
  await expect(page.getByRole("heading", { name: "Página não encontrada" })).toBeVisible();
});
