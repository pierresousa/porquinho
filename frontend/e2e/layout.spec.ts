import { expect, test, type Page } from "@playwright/test";

import { seed } from "./seed";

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
