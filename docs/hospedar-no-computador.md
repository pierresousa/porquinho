# Porquinho no seu computador

Este guia transforma um computador seu num servidor do Porquinho. O computador pode ser um notebook
antigo, um mini PC ou um Raspberry Pi. Os dados ficam só nele: ninguém mais tem acesso técnico a eles.

> Prefere não manter um computador ligado? Hospede nos serviços gratuitos da internet, como a
> versão oficial: veja [Hospedar na nuvem](../README.md#hospedar-na-nuvem-grátis) no README.

## O que você precisa

- Um computador que **fique ligado** e não entre em suspensão, com Windows, macOS ou Linux.
  - Precisa ter **4 GB de RAM** ou mais. O site é montado uma vez a cada atualização e isso pede memória.
  - Também serve um Raspberry Pi 4 ou 5 com 4 GB, rodando Linux de 64 bits.
- **Docker**:
  - Linux: instale o [Docker Engine](https://docs.docker.com/engine/install/).
  - Windows e macOS: instale o [Docker Desktop](https://www.docker.com/products/docker-desktop/).
    No Windows, ele usa o WSL 2, que o instalador configura.
- **Git**, para baixar e atualizar o código.
- Uma conta grátis no [Tailscale](https://tailscale.com). É ela que dá o endereço com HTTPS para abrir
  o Porquinho do celular. Há outras opções no passo 4.

Por que HTTPS? O login usa um cookie seguro, e instalar o app ou receber notificações no celular
também exigem HTTPS. Sem ele, o Porquinho só funciona no próprio computador.

## 1. Baixar o código

```bash
git clone https://github.com/pierresousa/porquinho.git
cd porquinho
```

## 2. Pegar o endereço HTTPS (Tailscale)

1. Instale o Tailscale no computador servidor e entre com a sua conta.
   No Linux: `curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up`.
2. No [painel do Tailscale](https://login.tailscale.com/admin/dns), ligue o **MagicDNS** e os
   **HTTPS Certificates**.
3. Veja o nome da máquina com `tailscale status`. O seu endereço será
   `https://NOME-DA-MAQUINA.SEU-TAILNET.ts.net`. Esse é o `PUBLIC_APP_URL`.

## 3. Configurar

```bash
cp server.env.example server.env
openssl rand -hex 32    # rode 2 vezes: um valor para POSTGRES_PASSWORD e outro para JWT_SECRET
```

Abra o `server.env` e preencha:

| Variável | O que colocar |
|---|---|
| `POSTGRES_PASSWORD` | um valor aleatório (só letras e números) |
| `JWT_SECRET` | outro valor aleatório, com 64 caracteres |
| `PUBLIC_APP_URL` e `CORS_ORIGINS` | o endereço do passo 2, igual nas duas |
| `CONTROLLER_NAME` e `CONTACT_EMAIL` | seu nome e e-mail: aparecem nos termos e na privacidade, porque quem hospeda responde pelos dados |

O `server.env` tem segredos e **não vai para o GitHub**: ele já está no `.gitignore`.

## 4. Subir

```bash
docker compose --env-file server.env -f docker-compose.server.yml up -d --build
```

A primeira vez demora alguns minutos. Depois, publique o site no endereço HTTPS:

```bash
sudo tailscale serve --bg 3000
```

Abra `https://NOME-DA-MAQUINA.SEU-TAILNET.ts.net` e crie sua conta.

**Quem pode abrir:**
- **Só aparelhos do seu Tailscale (recomendado).** Instale o app do Tailscale no seu celular. Para a
  família, convide as pessoas para o seu tailnet ou compartilhe a máquina com elas. Ninguém de fora
  enxerga o servidor.
- **Qualquer pessoa na internet.** Use `sudo tailscale funnel --bg 3000` no lugar do `serve`.
- **Com um domínio seu.** O [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/)
  (grátis) publica `http://localhost:3000` num endereço como `https://porquinho.seudominio.com.br`.
  Use esse endereço em `PUBLIC_APP_URL` e `CORS_ORIGINS` e suba de novo com o comando acima.

Nos três casos **nenhuma porta é aberta no roteador**. O compose só escuta em `127.0.0.1`.

## 5. Manter ligado

- **Desligue a suspensão** do computador. No notebook, deixe na tomada.
- **Volta sozinho:** os containers têm `restart: unless-stopped`. Para isso valer depois de reiniciar
  o computador, o Docker precisa iniciar junto com o sistema:
  - Linux: `sudo systemctl enable docker`.
  - Docker Desktop: marque "Start when you sign in".
- **Para ver os registros:** `docker compose -f docker-compose.server.yml logs -f api`.

## 6. Backup (importante)

Os dados ficam no volume `pgdata` do Docker. Se o disco morrer, eles vão junto, então faça cópias.

```bash
mkdir -p backups
docker compose -f docker-compose.server.yml exec -T db \
  pg_dump -U porquinho -Fc porquinho > "backups/porquinho-$(date +%F).dump"
```

Guarde as cópias **fora** desse computador, por exemplo num HD externo ou numa nuvem sua. Se a cópia
for para a nuvem, criptografe antes:

```bash
gpg --symmetric --cipher-algo AES256 backups/porquinho-AAAA-MM-DD.dump
```

**Backup automático toda semana** (Linux e macOS, com `crontab -e`):

```cron
0 3 * * 0 cd /caminho/para/porquinho && docker compose -f docker-compose.server.yml exec -T db pg_dump -U porquinho -Fc porquinho > "backups/porquinho-$(date +\%F).dump"
```

**Restaurar** (apaga o que está no banco e põe a cópia no lugar):

```bash
docker compose -f docker-compose.server.yml exec -T db \
  pg_restore -U porquinho -d porquinho --clean --if-exists < backups/porquinho-AAAA-MM-DD.dump
```

## 7. Atualizar

```bash
git pull
docker compose --env-file server.env -f docker-compose.server.yml up -d --build
```

As mudanças no banco (migrações) rodam sozinhas quando a API sobe. Faça um backup antes de atualizar.

## Opcionais

- **Open Finance (Meu Pluggy):** gere a chave como em [docs/open-finance.md](open-finance.md) e
  coloque em `OPENFINANCE_KEY`.
  - No painel do Pluggy, em "Domínios permitidos do Connect", use o seu endereço.
  - Cada pessoa continua usando a própria conta do Meu Pluggy.
- **Lembretes diários:** defina `CRON_SECRET` e agende no próprio computador (`crontab -e`):
  ```cron
  17 9 * * * curl -fsS -X POST -H "X-Cron-Secret: SEU_CRON_SECRET" http://127.0.0.1:3000/api/v1/internal/reminders/run
  ```
- **Login com Google e e-mail de recuperação de senha:** siga o README.
  - O endereço de retorno do Google é `PUBLIC_APP_URL` + `/api/v1/auth/google/callback`.
  - Sem e-mail configurado, quem esquecer a senha não consegue recuperar sozinho. Nesse caso, prefira o
    login com Google.
- **Cripto em Ethereum, Arbitrum e Polygon:** `ETHERSCAN_API_KEY`, chave grátis do Etherscan.

Depois de mudar o `server.env`, rode o comando do passo 4 de novo.

## Segurança

- **Mantenha o sistema e o Docker atualizados.** Atualize o Porquinho com o passo 7.
- **Não abra a porta 3000 nem a do banco (5432) no roteador.** Use o Tailscale ou o Cloudflare Tunnel.
- **Proteja o computador:** use senha forte no usuário e criptografia de disco (BitLocker, FileVault ou
  LUKS). Assim, se o computador for roubado, os dados não ficam legíveis.
- **Se abrir para outras pessoas,** revise `/termos` e `/privacidade`. Elas descrevem a versão
  oficial: troque o que for diferente no seu caso, como onde os dados ficam e quais serviços você usa.
