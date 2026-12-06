# Perguntar: sugestões enviadas pelas pessoas

Quando o Perguntar não entende uma pergunta (ou responde errado), a pessoa pode tocar em
"Enviar esta pergunta" / "Resposta errada?". Fica guardado só:

- o texto da pergunta, com números trocados por `#` e e-mails por `[e-mail]`;
- como o Porquinho entendeu (as etiquetas da resposta) e o comentário, se houver;
- a data.

Não fica guardado quem enviou nem de qual espaço. É opcional e está descrito na política de
privacidade.

## Ler as sugestões

Use o mesmo segredo dos lembretes (`CRON_SECRET`, no Render):

```bash
curl -s -H "X-Cron-Secret: $CRON_SECRET" https://porquinho-api-e7f3.onrender.com/api/v1/ask/internal/feedback | jq
```

Depois de ensinar o caso (sinônimos em `ask/parser.py`, empresas em `ask/brands.py`, assuntos
em `ask/topics.py`), apague a sugestão:

```bash
curl -s -X DELETE -H "X-Cron-Secret: $CRON_SECRET" \
  https://porquinho-api-e7f3.onrender.com/api/v1/ask/internal/feedback/ID
```
