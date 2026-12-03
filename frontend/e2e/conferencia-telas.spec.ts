import { expect, test, type Page, type TestInfo } from "@playwright/test";

import { seed } from "./seed";

/**
 * Conferência de telas: abre cada tela com dados parecidos com os reais, no celular e no computador, e
 * procura os defeitos que já apareceram em produção:
 *  - número em notação científica ("4E+1%"), NaN, undefined, Infinity, [object Object];
 *  - tela mais larga que o celular (rolagem para o lado);
 *  - botão "+" (lançamento rápido) por cima de outro botão ou link.
 * Cada tela vira uma imagem no relatório (artefato "conferencia-telas" do workflow) para olhar com calma.
 */

const PAGES: { path: string; tabs?: string[] }[] = [
  { path: "/dashboard" },
  { path: "/transacoes" },
  { path: "/relatorios" },
  {
    path: "/planejamento",
    tabs: ["Projeção", "Objetivos", "Caixinhas", "Orçamentos", "Contas fixas e renda", "Financiamentos", "Simular compra", "Independência"],
  },
  { path: "/investimentos", tabs: ["Patrimônio", "Reserva", "Ações", "Cripto", "Imposto de Renda"] },
  { path: "/importar" },
  { path: "/cartoes" },
  { path: "/calendario" },
  { path: "/revisao" },
  { path: "/fechamento" },
  { path: "/perguntar" },
  { path: "/divisoes" },
  { path: "/configuracoes" },
];

const BROKEN_TEXT = /\d[eE][+-]\d|\bNaN\b|\bundefined\b|\bInfinity\b|\[object Object\]/;

async function settle(page: Page) {
  // Algumas telas buscam de novo a cada poucos segundos (cotações): "networkidle" com limite curto.
  await page.waitForLoadState("networkidle", { timeout: 4000 }).catch(() => undefined);
  await page.waitForTimeout(300);
}

async function check(page: Page, testInfo: TestInfo, name: string) {
  await settle(page);

  const text = await page.locator("main").innerText();
  const broken = text.split("\n").filter((line) => BROKEN_TEXT.test(line));
  expect.soft(broken, `${name}: texto com número quebrado`).toEqual([]);

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect.soft(overflow, `${name}: tela mais larga que o celular`).toBeLessThanOrEqual(0);

  // Botão "+" por cima de algo clicável no fim da página: lá não dá para rolar e tirar o item de baixo dele.
  const fab = page.locator("[data-quick-add]");
  if (await fab.isVisible()) {
    for (const where of ["bottom"] as const) {
      await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
      await page.waitForTimeout(150);
      const covered = await page.evaluate(() => {
        const plus = document.querySelector("[data-quick-add]")!.getBoundingClientRect();
        const hits: string[] = [];
        for (const el of document.querySelectorAll<HTMLElement>("main a, main button, main input, main select, main textarea, [data-bottom-bar] button")) {
          const r = el.getBoundingClientRect();
          if (!r.width || !r.height || getComputedStyle(el).visibility === "hidden") continue;
          const overlapW = Math.min(r.right, plus.right) - Math.max(r.left, plus.left);
          const overlapH = Math.min(r.bottom, plus.bottom) - Math.max(r.top, plus.top);
          if (overlapW > 4 && overlapH > 4) hits.push((el.innerText || el.getAttribute("aria-label") || el.tagName).trim().slice(0, 40));
        }
        return hits;
      });
      expect.soft(covered, `${name}: botão "+" por cima de ${covered.join(", ")} (fim da página, ${where})`).toEqual([]);
    }
    await page.evaluate(() => window.scrollTo(0, 0));
  }

  await testInfo.attach(`${testInfo.project.name} ${name}`, {
    body: await page.screenshot({ fullPage: true }),
    contentType: "image/png",
  });
}

test("conferência de telas", async ({ page }, testInfo) => {
  test.setTimeout(420_000);
  await seed(page.request, `telas-${testInfo.project.name}-${Date.now()}@porquinho.com.br`);

  for (const { path, tabs } of PAGES) {
    await page.goto(path);
    await expect(page.locator("main")).toBeVisible();
    if (!tabs) {
      await check(page, testInfo, path);
      continue;
    }
    for (const tab of tabs) {
      await page
        .getByRole("tab", { name: tab, exact: true })
        .or(page.getByRole("button", { name: tab, exact: true }))
        .first()
        .click();
      await check(page, testInfo, `${path} · ${tab}`);
    }
  }
  await page.goto("/fechamento");
  await check(page, testInfo, "/fechamento (mês anterior)");
});
