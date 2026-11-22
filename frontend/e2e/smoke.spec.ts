import { expect, test } from "@playwright/test";

test("cadastro, conta, lancamento e sair", async ({ page }, testInfo) => {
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
  const submit = page.getByRole("button", { name: "Adicionar", exact: true });
  // Diagnóstico temporário: posição do botão em quadros seguidos.
  const boxes = await submit.evaluate(async (el) => {
    const out: string[] = [];
    for (let i = 0; i < 5; i++) {
      const r = el.getBoundingClientRect();
      out.push(`${r.x.toFixed(1)},${r.y.toFixed(1)},${r.width.toFixed(1)}x${r.height.toFixed(1)}`);
      await new Promise((ok) => requestAnimationFrame(() => ok(null)));
    }
    const dlg = el.closest("[role=dialog]") as HTMLElement;
    const d = dlg.getBoundingClientRect();
    const sc = el.closest(".overflow-y-auto") as HTMLElement;
    return { boxes: out, dialog: `${d.y.toFixed(1)} h=${d.height.toFixed(1)}`, scroll: `${sc.scrollTop}/${sc.scrollHeight}/${sc.clientHeight}`, vv: `${window.innerWidth}x${window.innerHeight} vv=${window.visualViewport?.width}x${window.visualViewport?.height} scale=${window.visualViewport?.scale}`, docW: document.documentElement.scrollWidth };
  });
  console.log("DIAG", testInfo.project.name, JSON.stringify(boxes));
  await submit.click({ timeout: 10_000 });
  await expect(page.locator("text=Café E2E >> visible=true").first()).toBeVisible();

  // Sair
  await page.goto("/configuracoes");
  await page.locator("main").getByRole("button", { name: "Sair", exact: true }).click();
  await expect(page).toHaveURL(/\/login/);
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
