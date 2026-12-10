# Open Finance (Meu Pluggy)

Cada pessoa usa a **própria** conta do Meu Pluggy: ela cadastra no Porquinho o Client ID e o
Client Secret de uma aplicação dela no painel do Pluggy. O Porquinho não tem credencial própria
do Pluggy.

## Ativar no servidor

A integração só liga com a variável `OPENFINANCE_KEY` no Render: uma chave AES-256 (32 bytes em
base64) que cifra as credenciais de cada pessoa antes de irem para o banco.

```bash
python3 -c "import secrets, base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Cole o resultado em Render → porquinho-api → Environment → `OPENFINANCE_KEY` e faça o deploy.

- **Nunca** coloque essa chave no código, no GitHub ou no banco. Guarde uma cópia num gerenciador
  de senhas: sem ela, as credenciais guardadas não abrem mais (as pessoas teriam de salvar de novo).
- O backup do banco leva só o texto cifrado. Quem tiver só o backup (ou só o banco) não lê nada.
- Trocar a chave invalida as credenciais já salvas: cada pessoa vê o aviso e salva de novo.

## Como funciona

| Etapa | O que acontece |
|---|---|
| Salvar credencial | `PUT /openfinance/credentials`: conferida no Pluggy (`POST /auth`) e só então cifrada (AES-256-GCM, amarrada ao id da conexão). Nunca volta na API nem vai para logs. |
| Conectar | `POST /openfinance/connect-token` gera um token de uso único para o widget do Pluggy no navegador (ele só enxerga a própria conexão). O id da conexão volta para `POST /openfinance/items`. |
| Contas | Cada conta do Pluggy é ligada a uma conta do Porquinho (`PUT /openfinance/accounts/{id}`), ou ignorada. |
| Sincronizar | `POST /openfinance/sync` (botão) ou `?auto=true` (ao abrir o app, uma vez por dia). Conta: só `POSTED`. Cartão: `POSTED` e `PENDING` (fatura aberta; muitos bancos só enviam depois do fechamento). Primeira vez 90 dias, depois a partir da última data com 10 dias de folga (cartão: 45). Vira uma importação comum (histórico, desfazer, mesmas regras de duplicata). Id guardado: `providerId` (id do banco, estável) ou, sem ele, o id do Pluggy. Lançamento já visto por qualquer um dos dois não volta, nem se a pessoa apagou; se voltar com data/valor confirmados, atualiza. No fechamento o Pluggy pode apagar e recriar o lançamento com id novo: um lançamento do Pluggy que sumiu da janela é casado com o novo (mesmo valor, ±3 dias) e só tem data/valor atualizados. |
| Desconectar | `DELETE /openfinance` apaga credencial, conexões e vínculos. Os lançamentos ficam. |

Sem webhooks: o Meu Pluggy atualiza uma vez a cada 24 h e o Render grátis dorme, então buscar
quando a pessoa abre o app é mais simples e não exige uma URL pública recebendo chamadas.

## Termos do Pluggy

O Meu Pluggy é gratuito para **uso pessoal** (até 5 conexões, todas do mesmo titular). Usar os
dados dentro de um produto para outras pessoas pode exigir plano pago. Antes de abrir para mais
gente, confirme o uso com o Pluggy (meu-suporte@pluggy.ai).
