# 🐷 Porquinho Finance

Gestão financeira pessoal, familiar e de investimentos — web responsiva (desktop e celular).

**Acesse:** https://porquinho-finance.vercel.app

| Camada | Stack | Hospedagem (free) |
|---|---|---|
| `frontend/` | Next.js 16 (App Router) · React 19 · TypeScript · Tailwind CSS 4 | Vercel |
| `backend/` | FastAPI · SQLAlchemy 2 (async) · Alembic · Pydantic 2 | Render |
| Banco | PostgreSQL 17 | Neon (ou Supabase) |

## Estado atual: Fase 21

**Fases 17–21 — planejar, acompanhar e lembrar**
- **Orçamento por categoria** com aviso a partir de 80%, **fora do padrão** (categoria acima da
  média) e **fechamento do mês** (`/fechamento`).
- **Contas fixas achadas nos extratos** ("Parece conta fixa") e **lembretes de importação**
  no app, por e-mail e no celular.
- **Objetivos com prazo**: quanto guardar por mês e se cabe na projeção.
- **Investimentos**: xpub/ypub/zpub (Trezor/Ledger), custo real das entradas de cripto,
  **patrimônio total** com histórico e **rascunho do Imposto de Renda**.
- **Família e celular**: quem gastou no grupo, "Dividir" direto do extrato, botão de
  **lançamento rápido** e **notificações no aparelho** (Web Push, sem configuração).

Agendamento diário (lembretes e avisos de orçamento): defina `CRON_SECRET` no Render e, no
GitHub, o segredo `CRON_SECRET` e a variável `REMINDERS_URL`
(`https://SUA-API/api/v1/internal/reminders/run`). Ver `.github/workflows/reminders.yml`.

**Fase 16 — divisão de despesas (estilo Splitwise)**
- Crie uma **divisão** (viagem, churrasco, república), mande o **link de convite** e cada um
  lança o que gastou. O Porquinho mostra o saldo de cada parte e **quem paga quem** com o menor
  número de transferências; dá para marcar o pagamento como feito.
- Despesas podem ser divididas entre todos (inclusive quem entrar depois) ou só entre algumas
  partes, e podem ser editadas depois de lançadas.
- **Acompanhantes**: um amigo pode representar mais gente (esposa, filho…) — aparece como uma
  parte, mas cada pessoa conta na divisão.
- **Família como uma parte só**: criando num grupo (ou entrando "com a família"), você escolhe
  quem da família participa. Todos contam na conta, mas a família paga e recebe por quem a
  cadastrou (o principal). Quem é da família também vê e lança.
- O convite vale só para a divisão (14 dias, várias pessoas): ninguém entra no seu workspace
  nem vê suas finanças.

**Fase 15 — reserva compartilhada**
- Num grupo, cada pessoa tem a **sua parte** da reserva: informa o próprio saldo, registra e
  vincula os próprios aportes. O total do grupo é a soma das partes, e todos veem tudo
  (quem guarda quanto, fatia de cada um, última atualização). Só o dono altera a própria parte.
- O saldo informado é uma "foto": aportes com data anterior a ela não somam de novo.


**Fase 14 — acesso e observabilidade**
- **Entrar com Google** (OAuth 2.0 + PKCE). Mesma conta se o e-mail for igual; quem entra só
  pelo Google pode criar uma senha em Configurações.
- **Esqueci minha senha**: link por e-mail (30 min, uso único, encerra as outras sessões).
  E-mail enviado pela API HTTP da Brevo — o Render grátis bloqueia SMTP.
- **Cripto em R$ ou US$** (a escolha fica salva no aparelho).
- **Observabilidade**: código de erro em toda resposta, requisições lentas (> 1,5 s) e erros
  500 como aviso no log, erros das telas enviados ao servidor, e Sentry opcional (`SENTRY_DSN`).

### Configurar o login com Google (grátis)
1. [console.cloud.google.com](https://console.cloud.google.com) → crie um projeto → **APIs e serviços → Tela de consentimento OAuth**:
   tipo *Externo*, nome “Porquinho”, seu e-mail; escopos padrão (email, profile, openid); publique o app.
2. **Credenciais → Criar credenciais → ID do cliente OAuth → Aplicativo da Web**.
   *URI de redirecionamento autorizado*: `https://SEU-APP.vercel.app/api/v1/auth/google/callback`.
3. No Render (porquinho-api) → Environment: `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET`
   (o endereço do app vem de `CORS_ORIGINS`; use `PUBLIC_APP_URL` se for outro).

### Configurar o e-mail de recuperação (grátis, 300 e-mails/dia)
1. Crie uma conta em [brevo.com](https://www.brevo.com) → **Senders** → adicione e confirme o
   e-mail remetente (pode ser seu Gmail).
2. **SMTP & API → API Keys** → gere uma chave.
3. No Render: `BREVO_API_KEY` e `EMAIL_FROM` (o remetente confirmado).

Sem isso, a tela “Esqueci minha senha” avisa que o e-mail não está configurado e sugere
entrar com o Google.


**Fase 13 — investimentos e ajustes**
- Layout: nenhuma tela fica mais larga que o celular (teste E2E com dados realistas).
- **Reserva**: informe o saldo de hoje; a diferença em atualizações futuras vira rendimento.
  Aportes e resgates podem ser **vinculados a lançamentos do extrato** (o lançamento vira
  transferência e sai das despesas; desfazer o vínculo devolve o tipo original).
- **Cripto**: cole o endereço e o app procura em todas as redes (Bitcoin; Ethereum, Arbitrum,
  Polygon, Linea, Scroll e Gnosis via Etherscan grátis; Base, OP, Avalanche e BNB via Routescan).
  Preço médio das compras por período. Alertas de golpe: endereço parecido (address poisoning)
  e tokens falsos com nome de moeda famosa — ficam fora do preço médio.
- **Ações/FIIs/ETFs/BDRs**: operações (compra, venda, desdobramento), preço médio com custos,
  cotação (Yahoo Finance; `BRAPI_TOKEN` opcional como reserva), proventos e yield on cost,
  controle da isenção de R$ 20 mil/mês e IR mensal estimado (prejuízos, IRRF, DARF 6015).


**Fase 12 — relatórios e planejamento**
- **Relatórios**: ano inteiro ou período escolhido — mês a mês, por categoria (com tabela
  mês × categoria), onde mais gastou, maiores gastos e comparação com o período anterior.
  No ano atual, os meses que faltam podem aparecer com a projeção.
- **Planejamento → Projeção**: próximos 6/12/24 meses = renda (promessas de salário) −
  contas fixas − parcelas já assumidas − financiamentos − gastos do dia a dia (média dos
  últimos meses menos fixas e financiamentos, ou um valor informado).
- **Contas fixas** (aluguel, luz, internet…).
- **Financiamentos**: cadastro manual (Price/SAC, TR, seguros) ou importação do PDF
  “Evolução do saldo devedor” do Sicoob, lido só em memória (nome/CPF/endereço não são
  guardados). Saldo devedor, prestações futuras, quitação prevista, amortizações extras e
  simulador “e se eu amortizar?”.


**Fase 11 — robustez**
- **Limite de tentativas**: 5 senhas erradas para o mesmo e-mail bloqueiam o login por 15 min
  (HTTP 429 com `Retry-After`); cadastro/login limitados a 20 por minuto por IP.
- **Alterar senha** em Configurações; encerra as sessões nos outros aparelhos.
- **Seus dados**: exportação das transações em CSV (abre no Excel) e backup completo em JSON.
- Cabeçalhos de segurança no app e na API (CSP, `X-Frame-Options`, HSTS…), código de erro
  (`X-Request-ID`) em toda resposta e no log do Render, páginas de erro e 404 amigáveis.
- **Instalável** na tela inicial (manifest + ícones; sem service worker, para nunca mostrar
  saldo desatualizado em cache).
- **Testes E2E** (Playwright, desktop + celular) no CI: cadastro → conta → lançamento → sair.

- Cadastro e login (nome, e-mail, senha) com **Argon2id**.
- **JWT de acesso** (15 min, em memória no navegador) + **refresh token opaco** em cookie `httpOnly`,
  com rotação e detecção de reuso (token roubado derruba a família inteira de sessões).
- **Workspaces**: cada usuário ganha um workspace *Pessoal* no cadastro. Grupos (ex.: "Família")
  são workspaces do tipo `group` (convites na Fase 6). O contexto ativo vai no header
  `X-Workspace-Id`; sem header, a API usa o pessoal.
- Layout responsivo: sidebar no desktop, barra superior + navegação inferior no celular,
  seletor de contexto Pessoal ↔ Grupo.
- CI no GitHub Actions (lint, migrações ida-e-volta, testes, build do frontend).
- **Fase 2:** contas (corrente, cartão, dinheiro), categorias padrão + personalizadas e
  transações manuais com filtros por mês, conta, categoria, tipo e busca. Valores têm sinal
  (negativo = saída); transferências e pagamentos de fatura ficam fora dos totais.
- **Fase 3:** importação de extratos com revisão antes de salvar.
  - Nubank: CSV e PDF da conta e da fatura · Itaú: PDF do extrato e da fatura · OFX de qualquer banco.
  - Leitura 100% em memória (corpo cru da requisição, sem multipart → nada vai para o disco).
  - Deduplicação por (conta, data, valor, ocorrência) — independe da descrição, então
    importar o CSV e o PDF do mesmo mês não duplica.
  - Pix para o próprio titular vira transferência; categorias sugeridas por palavras-chave e,
    na fatura Itaú, pela categoria que o próprio banco imprime.
  - Histórico de importações com "desfazer".
  - Para adicionar um banco: `backend/app/modules/imports/parsing/` (um módulo + detecção em `detect.py`).
- **Fase 4:** categorização com retroalimentação (`backend/app/modules/categorization/`).
  - Cada escolha/correção de categoria vira uma regra do workspace (`categorization_rules`)
    sobre a "chave do estabelecimento" (descrição sem prefixos de banco, números e parcelas).
  - Ordem: regra exata → regra "contém" (gerada quando variações do mesmo nome recebem a mesma
    categoria, ex.: `uber`) → similaridade de trigramas → palavras-chave fixas.
  - Confirmações aumentam a confiança; correções trocam a categoria da regra; regras "contém"
    contrariadas perdem confiança e são removidas.
  - Cada evento vai para `categorization_feedback`, que alimenta a taxa de acerto em Configurações.
  - Sugestão ao digitar a descrição, selo "aprendido" na importação e botão para aplicar as
    regras às transações sem categoria.
- **Fase 5:** dashboard (`GET /dashboard`) e meta de economia (`PATCH /workspaces/current`).
  - Ganhos, despesas, saldo e taxa de economia do mês; evolução dos últimos 12 meses;
    gastos por categoria; ritmo diário de gastos × ritmo que mantém a meta.
  - Meta = % mínima da renda que não deve ser gasta. Limite = ganhos × (1 − meta).
    Status: no caminho (< 85% do limite), atenção (85–100%), ultrapassada (> 100%) —
    sempre com ícone + texto, nunca só cor.
  - Gráficos com Recharts usando a paleta validada para daltonismo/contraste
    (tokens `--chart-*` em `globals.css`), tooltip em todos e tabela alternativa.
- **Fase 6:** grupos compartilhados (ex.: Família).
  - Criar grupo, convidar por link (`/convite/<token>`, uso único, 7 dias, opcionalmente
    restrito a um e-mail; no banco fica só o hash do token), aceitar com login/cadastro.
  - Papéis: dono (tudo, inclusive excluir o grupo e mudar papéis), admin (convida, remove
    membros, meta e nome) e membro (lança e edita; pode sair).
  - Cada lançamento mostra quem o criou; o espaço pessoal de cada um segue privado.
- **Fase 7:** promessa de salário (`/salary-promises`) e simulador (`POST /simulator`, sem gravar nada).
  - Projeção mês a mês: `sobra = renda prometida − gasto típico − parcelas já assumidas − compra`.
  - Gasto típico = média dos últimos 3 meses completos **sem** parcelas; parcelas futuras de
    compras já feitas são projetadas a partir da última parcela importada (ex.: 8/12).
  - À vista: saldo informado + sobras; parcelado: tabela Price quando há juros.
  - Veredito: tranquila / apertada (fura a meta ou sobra < 1 mês de gastos) / arriscada (fica negativo).
  - No dashboard, enquanto o salário do mês não cai, a meta usa a renda prometida.
- **Fase 8:** reserva de emergência (`/investments/reserve`) e ações provisionadas.
  - Meta = meses de cobertura × gasto médio real (últimos 6 meses completos, com parcelas),
    ou um valor fixo. Aportes e resgates (resgate não pode passar do saldo), progresso,
    meses cobertos e evolução de 12 meses.
  - Ações: tabela `stock_positions` e `GET /investments/stocks` prontos; aba marcada "Em breve".
- **Fase 9:** carteiras cripto por endereço público (`/crypto/*`).
  - Fontes on-chain: Bitcoin → mempool.space (grátis, sem chave); Ethereum, Arbitrum e Polygon →
    Etherscan V2 (chave grátis em `ETHERSCAN_API_KEY`); Base → Routescan (grátis, sem chave);
    BNB Chain → sem fonte gratuita hoje (tenta Routescan; com plano pago do Etherscan, funciona).
  - Lê transações normais, internas e de tokens ERC-20, com taxas de gas; sincronização incremental.
  - Preço médio = custo médio ponderado em R$: cotação diária em USD (Coinbase desde 2015;
    CoinGecko para os últimos 365 dias) × PTAX do Banco Central. Transferências entre carteiras
    cadastradas no mesmo espaço não contam como compra/venda.
  - Cotações e PTAX ficam em cache (`market_prices`, `fx_rates`) — reaproveitadas na Fase 10.
  - Sincronização só por interação: ao abrir a aba Cripto, as carteiras lidas há mais de 1 hora
    são atualizadas (`POST /crypto/sync-stale`); o botão "Sincronizar" força na hora.
- **Fase 10:** análise gráfica do Bitcoin (`GET /crypto/analysis/btc?range=4y&currency=usd|brl`).
  - Histórico diário desde 2015 (Coinbase), guardado em `market_prices`; só os dias novos são buscados.
  - Médias de 50/200 dias e 200 semanas, Mayer Multiple, Pi Cycle Top, máxima histórica e queda,
    topos/fundos locais (pivôs de ±90 dias), fase do ciclo pelo calendário do halving e zona
    indicativa (compra forte/compra/neutra/atenção/venda) com os motivos.
  - Gráfico com TradingView Lightweight Charts (escala log, marcadores e faixas de zona).
  - Sempre acompanhado do aviso: ferramenta analítica, não recomendação financeira.

## Arquitetura de rede

```
Navegador ──► https://SEU-APP.vercel.app/api/*  ──(rewrite do Next.js)──►  Render /api/*
                 └─ cookie de refresh é do domínio da Vercel (first-party)
```

O navegador nunca chama o Render diretamente. Assim o cookie de refresh é *first-party*
e funciona no Safari/iOS (que bloqueia cookies de terceiros). Não é preciso configurar
CORS com credenciais entre domínios diferentes.

## Rodando localmente

Pré-requisitos: Docker, Node 20.9+ (recomendado 22) e, opcionalmente, Python 3.12.

```bash
# 1. Banco + API (http://localhost:8000/api/docs)
docker compose up --build

# 2. Frontend (http://localhost:3000)
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

### Testes do backend

```bash
docker compose up -d db          # o container já cria o banco porquinho_test
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q                        # usa porquinho_test em localhost:5432
ruff check .
```

### Testes E2E (Playwright)

Com a API e o frontend rodando (passos acima):

```bash
cd frontend
npx playwright install chromium
npm run e2e
```

### Nova migração

```bash
cd backend
alembic revision --autogenerate -m "descricao"   # revise o arquivo gerado!
alembic upgrade head
```

Ao criar models num módulo novo, importe-os em `backend/app/models.py`.

## Deploy (tudo gratuito, a partir do GitHub)

### 1. Banco — Neon
1. Crie um projeto em <https://neon.tech> na região **AWS US East (N. Virginia)**.
2. Copie a *connection string* **direta** (host **sem** `-pooler`). Ela vem como
   `postgresql://usuario:senha@ep-xxx.us-east-1.aws.neon.tech/neondb?sslmode=require`.
   A API converte para `asyncpg` e trata o `sslmode` sozinha.

> Por que a direta? O pooler do Neon (PgBouncer em modo transação) não combina com os
> *prepared statements* do asyncpg. Para o volume de um app pessoal, a conexão direta basta.

### 2. API — Render
1. Em <https://render.com>: **New → Blueprint** e selecione o repositório (usa `render.yaml`).
2. Preencha as variáveis pedidas:
   - `DATABASE_URL` = string do Neon;
   - `CORS_ORIGINS` = URL da Vercel (pode ajustar depois do passo 3).
3. `JWT_SECRET` é gerado automaticamente. As migrações rodam a cada deploy.
4. Teste: `https://<seu-servico>.onrender.com/api/v1/health` → `{"status":"ok"}`.

### 3. Frontend — Vercel
1. Em <https://vercel.com>: **Add New → Project**, importe o repositório.
2. **Root Directory**: `frontend` (o framework Next.js é detectado sozinho).
3. Variável de ambiente: `API_INTERNAL_URL` = `https://<seu-servico>.onrender.com`.
4. Deploy. Cada push na `main` publica de novo; cada PR ganha uma URL de preview.

### Variáveis de ambiente

| Onde | Variável | Exemplo / descrição |
|---|---|---|
| Render | `ENVIRONMENT` | `production` (exige `JWT_SECRET` forte e `COOKIE_SECURE=true`) |
| Render | `DATABASE_URL` | connection string direta do Neon |
| Render | `JWT_SECRET` | gerado pelo Render (≥ 32 caracteres) |
| Render | `CORS_ORIGINS` | `https://SEU-APP.vercel.app` (separe várias por vírgula) |
| Render | `COOKIE_SECURE` | `true` |
| Vercel | `API_INTERNAL_URL` | `https://porquinho-api.onrender.com` |
| GitHub (opcional) | `KEEPALIVE_URL` (variável de repositório) | ativa o ping em `keepalive.yml` |
| Render (opcional) | `ETHERSCAN_API_KEY` | ativa Ethereum, Arbitrum e Polygon |
| Render (opcional) | `COINGECKO_API_KEY` | Demo key; melhora o limite da cotação atual |
| Render (opcional) | `PUBLIC_APP_URL` | endereço do app (padrão: a 1ª origem de `CORS_ORIGINS`) |
| Render (opcional) | `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | ativa “Continuar com Google” |
| Render (opcional) | `BREVO_API_KEY` / `EMAIL_FROM` | ativa o e-mail de “Esqueci minha senha” |
| Render (opcional) | `SENTRY_DSN` | monitoramento de erros (sem dados pessoais) |
| Render (opcional) | `BRAPI_TOKEN` | cotação reserva da B3 |

### Limitações do plano gratuito
- **Vercel Hobby**: até 100 publicações por dia, contando prévias. Por isso o
  `frontend/vercel.json` publica **só o `main`**; branches de trabalho não geram prévia
  (os testes de ponta a ponta rodam no GitHub Actions). Para ver uma prévia de um branch,
  use *Deployments → Create Deployment* na Vercel e escolha o branch.
- **Render free** dorme após ~15 min sem uso; o primeiro acesso pode levar até ~1 min
  (o app mostra "Acordando o servidor…"). O `keepalive.yml` é opcional; leia o
  comentário dele sobre a cota de minutos do Actions.
- O Render free não tem disco persistente nem cron. Isso não atrapalha: extratos nunca vão
  para o disco, e as carteiras cripto são sincronizadas quando você abre a aba Cripto.
- O limite de tentativas de login fica na memória do servidor: zera quando o Render reinicia.

## Backup e restauração

1. **Dentro do app** — Configurações → *Seus dados* → *Backup completo (JSON)*. Faça isso
   para cada contexto (Pessoal e cada grupo). O arquivo contém suas finanças: guarde-o em
   local seguro e **não** o coloque no GitHub.
2. **Neon (restauração do banco inteiro)** — o plano gratuito guarda um histórico curto de
   alterações (*restore window*). Se algo der errado: Neon → seu projeto → **Branches** →
   *Restore* (ou crie um branch a partir de um horário anterior), confira os dados e troque a
   `DATABASE_URL` no Render, se tiver criado um branch novo.
3. **Cópia manual completa** (opcional, no seu computador):
   `pg_dump "<connection string do Neon>" -Fc -f porquinho.dump` e, para restaurar,
   `pg_restore -d "<connection string>" --clean porquinho.dump`.

## Privacidade
- Extratos são processados **somente em memória** e descartados após a leitura (Fase 3).
- `.gitignore` bloqueia `*.ofx` e pastas `extratos/`. **Nunca** faça commit de extratos
  reais; fixtures de teste devem ser anonimizadas.

## Roadmap

| Fase | Entrega |
|---|---|
| ✅ 1 | Fundação, auth, workspaces, layout responsivo, CI/CD |
| ✅ 2 | Contas, categorias, transações manuais |
| ✅ 3 | Importação Nubank/Itaú (CSV, OFX, PDF) em memória + deduplicação |
| ✅ 4 | Categorização com retroalimentação |
| ✅ 5 | Dashboard + meta de economia |
| ✅ 6 | Grupos e convites por link |
| ✅ 7 | Promessa de salário + simulador de compras |
| ✅ 8 | Reserva de emergência + Ações (em breve) |
| ✅ 9 | Cripto on-chain: BTC + EVM (Ethereum, Base, Arbitrum, Polygon, BNB Chain) |
| ✅ 10 | Análise gráfica do Bitcoin |
| ✅ 11 | Robustez: limite de login, exportação, PWA, E2E, cabeçalhos de segurança |
| ✅ 12 | Relatórios por ano/período, projeção, contas fixas e financiamentos |
| ✅ 13 | Reserva ligada ao extrato, cripto multirrede com alertas de golpe, ações e IR |
| ✅ 14 | Login com Google, recuperação de senha, cripto em R$/US$, observabilidade (Sentry opcional) |
| ✅ 15 | Reserva compartilhada: cada pessoa cuida da sua parte, todos veem tudo |
| ✅ 16 | Divisão de despesas com amigos e famílias (estilo Splitwise) |
| ✅ 17 | Orçamentos por categoria, fora do padrão e fechamento do mês |
| ✅ 18 | Contas fixas automáticas e lembretes de importação |
| ✅ 19 | Objetivos com prazo |
| ✅ 20 | xpub, custo real cripto, patrimônio total e Imposto de Renda |
| ✅ 21 | Quem gastou, dividir pelo extrato, lançamento rápido e notificações |

## SEO

- Endereço público em `NEXT_PUBLIC_SITE_URL` (padrão `https://porquinho-finance.vercel.app`): usado em
  metadados, `sitemap.xml`, `robots.txt` e na imagem de compartilhamento (`/opengraph-image`).
- Telas com login, convites e redefinição de senha ficam fora dos buscadores (`robots.txt` + `X-Robots-Tag`).
- Google Search Console: verifique o domínio com a variável `NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION` (o código
  da meta tag) na Vercel e envie `https://porquinho-finance.vercel.app/sitemap.xml`.
