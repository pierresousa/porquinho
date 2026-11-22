import { expect, test, type Page } from "@playwright/test";

import { sicoobPdf } from "./sicoob-pdf";

/** No celular, nada pode alargar a página (senão o painel inferior sai da tela). */
async function expectNoHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
}

test("cadastro, conta, lancamento e sair", async ({ page }, testInfo) => {
  const email = `e2e-${testInfo.project.name}-${Date.now()}@porquinho.com.br`;

  // Cadastro
  await page.goto("/cadastro");
  await page.getByLabel("Nome").fill("E2E Teste");
  await page.getByLabel("E-mail").fill(email);
  await page.getByLabel("Senha").fill("senha-forte-123");
  await page.getByRole("button", { name: "Criar conta" }).click();
  await expect(page.getByRole("heading", { name: "Olá, E2E" })).toBeVisible();
  await expectNoHorizontalScroll(page);

  // Conta (recarregar a página testa a renovação da sessão pelo cookie)
  await page.goto("/configuracoes");
  await page.locator("#account-name").fill("Conta E2E");
  await page.getByRole("button", { name: "Adicionar conta" }).click();
  await expect(page.locator("main").getByText("Conta E2E", { exact: true })).toBeVisible();
  await expectNoHorizontalScroll(page);

  // Lançamento
  await page.goto("/transacoes");
  await expect(page.getByRole("heading", { name: "Transações" })).toBeVisible();
  await expectNoHorizontalScroll(page);
  await page.getByRole("button", { name: "Nova" }).click();
  await page.locator("#tx-amount").fill("12,50");
  await page.locator("#tx-description").fill("Café E2E");
  await page.getByRole("button", { name: "Adicionar", exact: true }).click();
  await expect(page.locator("text=Café E2E >> visible=true").first()).toBeVisible();

  // Outras telas cheias de tabelas/abas também não podem vazar na largura
  for (const path of ["/investimentos", "/planejamento", "/relatorios", "/importar"]) {
    await page.goto(path);
    await expect(page.locator("main h1").first()).toBeVisible();
    await expectNoHorizontalScroll(page);
  }

  // Planejamento: conta fixa entra na projeção
  await page.goto("/planejamento?aba=contas");
  await page.getByRole("button", { name: "+ Internet" }).click();
  await page.locator("#bill-amount").fill("120,00");
  await page.getByRole("button", { name: "Salvar", exact: true }).click();
  await expect(page.locator("main").getByText("Total ativo por mês: R$ 120,00")).toBeVisible();
  await page.getByRole("tab", { name: "Projeção" }).click();
  await expect(page.getByText("R$ 120,00/mês")).toBeVisible();

  // Financiamento importado do PDF (sintético)
  await page.getByRole("tab", { name: "Financiamentos" }).click();
  await page.getByRole("button", { name: "Importar extrato (PDF)" }).click();
  await page.locator('input[type="file"]').setInputFiles({ name: "sicoob.pdf", mimeType: "application/pdf", buffer: sicoobPdf() });
  await expect(page.getByText("2 pagas")).toBeVisible();
  await page.getByRole("button", { name: "Salvar financiamento" }).click();
  await expect(page.getByRole("heading", { name: "Financiamento imobiliário" })).toBeVisible();
  await expectNoHorizontalScroll(page);
  await page.locator("#extra-amount").fill("5000");
  await page.getByRole("button", { name: "Simular" }).click();
  await expect(page.getByText("Economia total")).toBeVisible();
  await page.goto("/planejamento");
  await expect(page.getByText("Como calculei")).toBeVisible();

  // Relatórios
  await page.goto("/relatorios");
  await expect(page.getByRole("heading", { name: "Gastos por categoria" })).toBeVisible();

  // Sair
  await page.goto("/configuracoes");
  await page.locator("main").getByRole("button", { name: "Sair", exact: true }).click();
  await expect(page).toHaveURL(/\/login/);

  // Recuperação de senha (sem e-mail configurado no CI: a tela explica a alternativa)
  await page.getByRole("link", { name: "Esqueci minha senha" }).click();
  await expect(page.getByRole("heading", { name: "Esqueci minha senha" })).toBeVisible();
  await expect(page.getByText("O envio de e-mails ainda não foi configurado")).toBeVisible();
  await page.goto("/redefinir-senha");
  await expect(page.getByText("Abra esta página pelo link que enviamos por e-mail.")).toBeVisible();
});

test("paginas publicas e cabecalhos de seguranca", async ({ page, request }) => {
  const res = await request.get("/login");
  expect(res.headers()["x-frame-options"]).toBe("DENY");
  expect(res.headers()["content-security-policy"]).toContain("frame-ancestors 'none'");
  const manifest = await request.get("/manifest.webmanifest");
  expect((await manifest.json()).short_name).toBe("Porquinho");

  await page.goto("/rota-que-nao-existe");
  await expect(page.getByRole("heading", { name: "Página não encontrada" })).toBeVisible();
});
