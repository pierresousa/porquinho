/**
 * Central de ajuda. Cada tópico tem duas camadas:
 *  - quick: "em 1 minuto" (2 a 4 frases curtas, para quem quer só usar);
 *  - details: "em detalhes" (para quem quer entender como funciona por dentro).
 * Ao mudar uma funcionalidade, atualize o tópico dela aqui.
 */

export type HelpBlock = { p: string } | { list: string[] } | { tip: string };

export interface HelpTopic {
  id: string; // âncora: /ajuda#id
  title: string;
  where?: string; // onde fica no app
  quick: string[];
  details: HelpBlock[];
}

export interface HelpGroup {
  title: string;
  topics: HelpTopic[];
}

export const HELP: HelpGroup[] = [
  {
    title: "Primeiros passos",
    topics: [
      {
        id: "comece-aqui",
        title: "Comece aqui",
        where: "Início",
        quick: [
          "Cadastre suas contas e cartões em Configurações.",
          "Importe o extrato do último mês (Mais → Importar).",
          "Confira as categorias sugeridas e confirme.",
          "Defina sua meta de economia no Início. Pronto: o painel já mostra quanto sobrou.",
        ],
        details: [
          { p: "O Porquinho funciona melhor quando recebe o extrato completo de cada mês, da conta corrente e do cartão de crédito. Com dois ou três meses importados, ele aprende suas categorias, calcula médias de gastos e passa a projetar os próximos meses." },
          { list: [
            "Conta corrente e cartão são cadastrados separados: cada extrato vai para a conta certa.",
            "Em um espaço familiar, indique o titular de cada conta: é assim que o painel sabe quem ganhou e quem gastou.",
            "Você não precisa digitar nada: o que vem do extrato já entra com data, valor e descrição. O lançamento rápido (botão +) serve para gastos em dinheiro ou para anotar algo antes de o extrato chegar.",
          ] },
          { tip: "Comece pelo mês passado completo. Meses pela metade deixam a meta e as médias estranhas." },
        ],
      },
      {
        id: "instalar",
        title: "Instalar no celular",
        quick: [
          "Abra o Porquinho no navegador do celular.",
          "Android (Chrome): menu ⋮ → Instalar app. iPhone (Safari): Compartilhar → Adicionar à Tela de Início.",
          "Ele abre como um app, em tela cheia, e pode mandar avisos.",
        ],
        details: [
          { p: "O Porquinho é um site que pode ser instalado (PWA). Não é preciso baixar nada de loja de aplicativos, e as atualizações chegam sozinhas." },
          { tip: "Os avisos no celular só funcionam com o app instalado no iPhone; no Android, funcionam também pelo navegador." },
        ],
      },
    ],
  },
  {
    title: "Dia a dia",
    topics: [
      {
        id: "importar",
        title: "Importar extratos e faturas",
        where: "Mais → Importar",
        quick: [
          "Escolha a conta, envie o arquivo do banco e revise a lista antes de confirmar.",
          "Aceita Nubank, Itaú e Inter (PDF/CSV), fatura do C6 (CSV) e OFX de qualquer banco.",
          "O arquivo não é guardado: só os lançamentos. Prefere automático? Veja Open Finance.",
        ],
        details: [
          { p: "Na revisão, cada lançamento aparece com a categoria sugerida. Você pode trocar a categoria, ignorar uma linha ou confirmar tudo. O que você corrige ensina o Porquinho para as próximas importações." },
          { list: [
            "Formatos: Nubank (CSV e PDF da conta e da fatura), Itaú (PDF do extrato e da fatura), Inter (PDF e CSV da conta, PDF da fatura), C6 (CSV da fatura) e OFX de Bradesco, Banco do Brasil, Santander, C6, Sicoob, Caixa e outros.",
            "Lançamentos repetidos não entram duas vezes: o Porquinho reconhece o que já foi importado, mesmo enviando o mesmo arquivo de novo.",
            "Quando o extrato traz o saldo do dia (OFX e Inter), ele é guardado e serve para estimar o saldo da conta.",
            "Uma importação errada pode ser desfeita em Importações recentes: todos os lançamentos dela saem juntos.",
          ] },
          { tip: "No internet banking, procure “exportar extrato” ou “Money/OFX”. O OFX costuma ser o formato mais completo." },
        ],
      },
      {
        id: "open-finance",
        title: "Open Finance (Meu Pluggy)",
        where: "Mais → Importar → Open Finance",
        quick: [
          "Conecte seus bancos no Meu Pluggy (grátis para uso pessoal) e os lançamentos entram sozinhos.",
          "Você cola o Client ID e o Secret da sua aplicação no Pluggy, conecta e escolhe em qual conta do Porquinho entra cada conta do banco.",
          "Sincroniza sozinho uma vez por dia, quando você abre o app, ou no botão Sincronizar agora.",
        ],
        details: [
          { list: [
            "Passo a passo: crie a conta em meu.pluggy.ai e autorize seus bancos (a autorização vale 1 ano); no painel do Pluggy (dashboard.pluggy.ai), crie uma aplicação só para o Porquinho e copie o Client ID e o Client Secret.",
            "No Porquinho, salve a credencial: ela é conferida no Pluggy antes de ser guardada. Depois, toque em Conectar o Meu Pluggy e escolha MeuPluggy na janela que abrir.",
            "Para cada conta do banco, escolha a conta do Porquinho que recebe os lançamentos (ou crie uma nova). Se você já importava extratos dela, escolha a mesma: o que já existe não é duplicado.",
          ] },
          { p: "Segurança: a credencial é guardada criptografada (AES-256) com uma chave que fica só no servidor, fora do banco de dados e dos backups. Ela nunca aparece de novo na tela nem nos registros. O acesso é só de leitura: o Open Finance do Meu Pluggy compartilha dados, não faz pagamentos. Ao desconectar, a credencial é apagada na hora." },
          { list: [
            "Na conta corrente entram só lançamentos já efetivados. No cartão entram também as compras da fatura aberta, se o banco as enviar pelo Open Finance (nem todos enviam antes de a fatura fechar).",
            "Cada sincronização aparece em Importações recentes e pode ser desfeita. Um lançamento que você apagar não volta nas próximas sincronizações.",
            "Na primeira vez, vêm os últimos 3 meses. Depois, só o que é novo.",
            "Contas correntes guardam o saldo informado pelo banco; cartões atualizam o limite.",
            "O Client Secret do Pluggy vence em 180 dias e a autorização do banco, em 1 ano. O Porquinho avisa 15 e 3 dias antes (notificação, Revisão do mês e na tela do Open Finance). Informe a data “válido até” do painel do Pluggy para o aviso ser exato; sem ela, contamos 180 dias a partir de quando você salvou.",
          ] },
          { tip: "Crie uma aplicação no Pluggy só para o Porquinho. Se um dia quiser cortar o acesso por lá, basta gerar um Secret novo." },
        ],
      },
      {
        id: "extrato",
        title: "Extrato, categorias e lançamento rápido",
        where: "Extrato",
        quick: [
          "Toque num lançamento para editar categoria, valor, data ou observação.",
          "O botão + (no Início e no Extrato) anota um gasto na hora.",
          "Cada categoria que você escolhe vira uma regra para os próximos lançamentos parecidos.",
        ],
        details: [
          { p: "A categorização automática olha a descrição (por exemplo, “IFD*” é iFood) e o histórico do seu espaço. Quando você corrige, a regra é atualizada; com o tempo, quase tudo chega categorizado." },
          { list: [
            "Tipos de lançamento: despesa, ganho, estorno, transferência entre contas, investimento e pagamento de fatura. Transferências, investimentos e pagamentos de fatura não contam como gasto nem como ganho, para nada ser contado duas vezes.",
            "Investimento (Outro → Investimento): Aplicação (o dinheiro saiu para um investimento), Resgate (voltou) ou Rebalanceamento (trocou de um investimento para outro). Fica fora do mês: o dinheiro continua seu, só mudou de lugar. Na importação, descrições como Aplicação, Resgate, Dinheiro guardado, CDB, RDB e Tesouro já vêm marcadas.",
            "Compras parceladas aparecem com “Parcela 3/10” e entram na projeção dos próximos meses.",
            "Filtros por mês, conta, categoria, tipo e busca por texto.",
          ] },
        ],
      },
      {
        id: "dividir-etiquetas",
        title: "Dividir um lançamento e etiquetas",
        where: "Extrato → abrir um lançamento",
        quick: [
          "Mercado com farmácia junto? Use “Dividir em categorias” no lançamento.",
          "Etiquetas livres (ex.: Viagem Praia) somam o custo de um evento.",
          "Relatórios → Etiquetas mostra o total de cada uma.",
        ],
        details: [
          { p: "Ao dividir, o lançamento original fica com a primeira parte e as outras viram lançamentos ligados a ele, no mesmo extrato. Totais, orçamentos e a fatura do cartão continuam batendo, e reimportar o extrato não duplica nada. Uma parte só desfaz a divisão; apagar uma parte devolve o valor ao original." },
          { p: "Etiquetas funcionam em qualquer mês: clicar numa etiqueta em Relatórios abre o Extrato com todos os lançamentos dela." },
        ],
      },
      {
        id: "painel",
        title: "Painel e meta de economia",
        where: "Início",
        quick: [
          "Ganhos, despesas, saldo e economia do mês.",
          "A meta de economia diz quanto da renda você quer guardar (ex.: 20%).",
          "No começo do mês aparece o resumo do mês anterior.",
        ],
        details: [
          { p: "A economia é o que sobrou do que entrou no mês. Enquanto o salário não caiu, a meta pode usar a renda prometida que você cadastrou em Contas fixas e renda, para mostrar se o mês está no caminho." },
          { list: [
            "Em um espaço familiar, os cards “Quem ganhou” e “Quem gastou” usam o titular de cada conta.",
            "Orçamentos e avisos de gastos fora do padrão aparecem no painel quando existem.",
            "Gastos pagos por uma caixinha não entram nas despesas do mês (veja Caixinhas).",
          ] },
        ],
      },
      {
        id: "revisao",
        title: "Revisão do mês",
        where: "Mais → Revisão do mês",
        quick: [
          "Uma lista do que falta para o mês ficar em dia.",
          "Extratos para importar, possíveis duplicatas, lançamentos sem categoria, contas fixas sugeridas e caixinhas por guardar.",
          "Cinco minutos por mês resolvem.",
        ],
        details: [
          { p: "Possíveis duplicatas são lançamentos com o mesmo valor, com até 2 dias de diferença e de origens diferentes (outro extrato ou digitado à mão). Você exclui um dos dois ou marca “não é duplicata”. Duas compras iguais no mesmo extrato não contam." },
          { p: "Contas fixas sugeridas vêm de gastos que se repetem todo mês nos seus extratos; ao confirmar, elas entram no planejamento e nos vencimentos." },
        ],
      },
      {
        id: "vencimentos",
        title: "Vencimentos e avisos",
        where: "Mais → Vencimentos",
        quick: [
          "Calendário do mês com contas fixas, faturas, prestações e DARF.",
          "Na véspera de cada vencimento, chega um aviso no celular.",
          "Ative os avisos em Configurações → Notificações.",
        ],
        details: [
          { p: "As faturas que ainda vão fechar aparecem estimadas com as parcelas já lançadas. O DARF de ações e de cripto aparece no último dia útil do mês seguinte à venda." },
          { p: "Os avisos são enviados uma vez por dia, de manhã. Cada aviso sai uma vez só. Além dos vencimentos, avisam sobre extratos atrasados, orçamentos perto do limite e caixinhas por guardar." },
        ],
      },
      {
        id: "cartoes",
        title: "Cartões: faturas e limite",
        where: "Mais → Cartões",
        quick: [
          "Cada fatura importada aparece com valor, vencimento e se foi paga.",
          "Informe o limite e o dia de vencimento no próprio card.",
          "A barra mostra quanto do limite já está ocupado, inclusive por parcelas futuras.",
        ],
        details: [
          { p: "A fatura conta como paga quando existe um “Pagamento de fatura” de valor parecido na conta corrente perto do vencimento, ou quando o pagamento aparece na fatura seguinte." },
          { p: "O limite ocupado soma faturas não pagas, lançamentos depois do último fechamento e todas as parcelas que ainda vão cair." },
        ],
      },
      {
        id: "perguntar",
        title: "Perguntar",
        where: "Mais → Perguntar",
        quick: [
          "Escreva como falaria: “quanto gastei com iFood em 2026?”.",
          "Entende totais, quantas vezes, médias, mês com mais gasto, maior compra, onde mais gastou e quanto sobrou.",
          "A resposta é calculada no Porquinho; nada vai para fora.",
        ],
        details: [
          { p: "Não entendeu ou respondeu errado? Toque em “Enviar esta pergunta” (ou “Resposta errada?”, com o que você esperava). Vai só o texto, com os números trocados por # e sem o seu nome; é assim que o Perguntar aprende novos jeitos de perguntar." },
          { p: "O assunto pode ser uma categoria (inclusive sinônimos, como “ônibus” para Transporte), um assunto mais específico que a categoria (“carro” junta combustível, estacionamento, pedágio, oficina, IPVA e seguro — sem Uber, 99 ou ônibus; também “gasolina”, “estacionamento”, “pedágio”, “oficina”), uma empresa como aparece na fatura (iFood ou “ifd”, 99, Uber, Mercado Livre…) ou uma etiqueta (#Viagem Praia). Erros de digitação são tolerados." },
          { list: [
            "Períodos: “em 2026”, “este mês”, “mês passado”, “em março”, “1º trimestre”, “desde março”, “de 01/03 a 15/03”, “nos últimos 3 meses”.",
            "Sem período, considera este ano (ou os últimos 12 meses para médias) e avisa na resposta.",
            "Os chips embaixo da resposta mostram como a pergunta foi entendida: confira se é o que você quis dizer.",
          ] },
        ],
      },
    ],
  },
  {
    title: "Planejamento",
    topics: [
      {
        id: "projecao",
        title: "Projeção",
        where: "Planejar → Projeção",
        quick: [
          "Os próximos 12 meses: renda, contas fixas, parcelas, financiamentos, caixinhas e o dia a dia.",
          "Mostra o primeiro mês que pode ficar no vermelho.",
        ],
        details: [
          { p: "A renda vem do que você cadastrou em Contas fixas e renda; sem isso, da média dos últimos meses. O dia a dia é a média dos gastos que não são contas fixas, parcelas nem financiamentos, e pode ser ajustado à mão." },
        ],
      },
      {
        id: "objetivos",
        title: "Objetivos",
        where: "Planejar → Objetivos",
        quick: [
          "Algo com valor e data: viagem, troca do carro, entrada do apartamento.",
          "Mostra quanto guardar por mês e se você está no ritmo.",
          "Com “Guardar na reserva”, o dinheiro fica separado dentro da reserva.",
        ],
        details: [
          { p: "“Guardei” e “Retirei” atualizam o objetivo. Se ele estiver marcado como “Guardar na reserva”, cada valor vira um aporte da reserva ligado ao objetivo: a reserva mostra quanto está separado para objetivos e a meta de emergência conta só a parte livre." },
          { tip: "Gasto que vai acontecer mas sem data certa (manutenção da casa, conserto do carro) funciona melhor como Caixinha." },
        ],
      },
      {
        id: "caixinhas",
        title: "Caixinhas",
        where: "Planejar → Caixinhas",
        quick: [
          "Separe aos poucos dinheiro para gastos que vão acontecer: casa, carro, presentes.",
          "Guardar conta como despesa do mês em que você guardou.",
          "Quando o gasto chega, ele sai da caixinha e não bagunça o mês.",
        ],
        details: [
          { p: "A caixinha é uma marcação no Porquinho: o dinheiro continua nas suas contas. Cada “Guardar” vira um lançamento “Caixinha …” na categoria Caixinhas, no dia que você escolher. “Retirar” sem gastar devolve o valor ao mês, como um estorno." },
          { list: [
            "Escolha as categorias da caixinha (ex.: Moradia): os gastos dessas categorias, a partir da data de início, aparecem no extrato como “pago pela caixinha” e ficam fora dos totais do mês, dos orçamentos e da meta.",
            "No lançamento, “Sai de uma caixinha?” permite tirar ou incluir um gasto específico.",
            "Se o gasto passar do que estava guardado, a caixinha fica negativa; os próximos depósitos cobrem.",
            "Valor por mês (opcional): entra na projeção, na Revisão do mês e no aviso do celular quando ainda falta guardar.",
            "No Patrimônio, as caixinhas aparecem à parte, com a opção de tirá-las do total.",
            "Cada “Guardou” e “Retirou” da lista pode ser corrigido (valor, dia, observação) ou apagado.",
            "Com valor alvo, dá para escolher “Juntar até” (um mês): o Porquinho mostra quanto guardar por mês para chegar lá e avisa se o valor mensal que você definiu não dá conta.",
            "Encerrar: o saldo volta para o mês e o histórico fica. Excluir de vez (para caixinha criada por engano): apaga o que foi guardado e retirado, e os gastos que ela pagou voltam a ser despesas normais.",
          ] },
        ],
      },
      {
        id: "orcamentos",
        title: "Orçamentos",
        where: "Planejar → Orçamentos",
        quick: [
          "Um limite por mês para as categorias que você quer controlar.",
          "Aviso quando passar de 80% do limite.",
        ],
        details: [
          { p: "O orçamento compara o gasto do mês até hoje com o limite e estima onde o mês vai fechar no ritmo atual. Gastos pagos por caixinhas não contam." },
        ],
      },
      {
        id: "contas-renda",
        title: "Contas fixas e renda (promessa de salário)",
        where: "Planejar → Contas fixas e renda",
        quick: [
          "Cadastre as contas que se repetem (aluguel, internet) e o salário que vai cair.",
          "A renda prometida alimenta a meta, a projeção e o simulador de compras.",
        ],
        details: [
          { p: "A “promessa de salário” é o valor que você espera receber e quando. Ela permite avaliar uma compra antes de o dinheiro entrar. Contas fixas aparecem nos vencimentos e são descontadas na projeção. Não cadastre aqui a prestação de financiamentos: ela vem da aba Financiamentos." },
        ],
      },
      {
        id: "financiamentos",
        title: "Financiamentos",
        where: "Planejar → Financiamentos",
        quick: [
          "Cadastre o financiamento (SAC ou Price) e acompanhe saldo, prestações e o que já foi pago.",
          "Compare amortizar, investir na Selic ou usar o FGTS.",
        ],
        details: [
          { p: "As simulações mantêm o mesmo dinheiro por mês em todos os cenários, para a comparação ser justa: amortizar reduz juros, investir rende a Selic, e o FGTS pode entrar nos dois. O resultado mostra quanto sobra no fim de cada caminho." },
        ],
      },
      {
        id: "simular-compra",
        title: "Simular uma compra",
        where: "Planejar → Simular compra",
        quick: [
          "Informe o valor e as parcelas: veja o impacto em cada mês.",
          "Compara à vista e parcelado com a sua renda e os compromissos já existentes.",
          "“À vista ou parcelado?”: qual vale mais deixando o dinheiro rendendo (Selic/CDI menos IR) até cada parcela.",
        ],
        details: [
          { p: "O simulador usa a renda prometida, as contas fixas, as parcelas já assumidas e a média do dia a dia para dizer se a compra cabe, em qual mês aperta e como fica a meta de economia." },
          { p: "“À vista ou parcelado?” compara as duas formas de pagar: se parcelar, o dinheiro do à vista fica aplicado (no % do CDI que você escolher, com a Selic de hoje do Banco Central) e cada parcela sai dele no mês dela, já descontado o IR da tabela regressiva (ou isento, para LCI/LCA/poupança). Mostra qual opção deixa você mais rico em dinheiro de hoje, quanto sobra no fim, os juros embutidos no parcelado e até que preço o à vista compensa." },
        ],
      },
      {
        id: "independencia",
        title: "Independência financeira",
        where: "Planejar → Independência",
        quick: [
          "Quanto patrimônio você precisa para viver de renda e em quanto tempo chega.",
          "Mostra quanto investir por mês para chegar no prazo escolhido.",
        ],
        details: [
          { p: "Tudo em valores de hoje. Os juros reais são o rendimento acima da inflação. A retirada é a fatia do patrimônio que você tira por ano para viver: com 4%, você precisa de 25 vezes o custo de vida anual. Retirada menor é mais segura, mas exige um patrimônio maior." },
          { tip: "Simulação com juros constantes. Refaça a conta de tempos em tempos; não é recomendação de investimento." },
        ],
      },
    ],
  },
  {
    title: "Investimentos",
    topics: [
      {
        id: "patrimonio",
        title: "Patrimônio",
        where: "Investir → Patrimônio",
        quick: [
          "Tudo o que você tem: dinheiro nas contas, reserva, ações, cripto e bens.",
          "Bens financiados podem descontar o que ainda deve.",
          "Abre na hora com o último cálculo e atualiza as cotações em seguida.",
        ],
        details: [
          { p: "Aplicações e resgates: quanto saiu das contas para investir e quanto voltou, mês a mês, pelos lançamentos do tipo Investimento. Se houver lançamentos antigos que parecem aplicação ou resgate (CDB, RDB, Tesouro, “dinheiro guardado”) mas estão como transferência, despesa ou ganho, aparece “Conferir e converter”: você desmarca o que não for investimento e converte o resto de uma vez." },
          { p: "O dinheiro nas contas usa o último saldo informado (ou trazido pelo extrato) mais os lançamentos depois dele. Bens como imóvel e carro são cadastrados à mão; se estiverem ligados a um financiamento, a dívida pode ser descontada do total." },
        ],
      },
      {
        id: "reserva",
        title: "Reserva de emergência",
        where: "Investir → Reserva",
        quick: [
          "Quanto você tem guardado e quantos meses de gastos isso cobre.",
          "Aportes, resgates e o saldo informado de tempos em tempos.",
        ],
        details: [
          { p: "A meta padrão é cobrir alguns meses do seu custo de vida médio. Quando há objetivos guardados na reserva, a meta considera só a parte livre." },
        ],
      },
      {
        id: "acoes",
        title: "Ações, FIIs e imposto",
        where: "Investir → Ações",
        quick: [
          "Importe as planilhas da Área do Investidor da B3 (negociação e movimentação).",
          "Preço médio, proventos e o imposto do mês (DARF) são calculados sozinhos.",
        ],
        details: [
          { p: "A planilha de negociação traz compras e vendas; a de movimentação traz dividendos, JCP, rendimentos, desdobramentos e bonificações. O que já está registrado não duplica." },
          { list: [
            "Ações: vendas até R$ 20 mil no mês são isentas; acima disso, 15% sobre o lucro.",
            "FIIs: 20% sobre o lucro, sem isenção.",
            "Prejuízos são guardados e compensados nos meses seguintes. O DARF (código 6015) vence no último dia útil do mês seguinte.",
          ] },
        ],
      },
      {
        id: "cripto",
        title: "Criptomoedas",
        where: "Investir → Cripto",
        quick: [
          "Cadastre só o endereço público ou a xpub da carteira. Nunca a chave privada.",
          "Histórico, preço médio e cotação são calculados a partir da blockchain.",
          "Vendas acima de R$ 35 mil no mês geram DARF.",
        ],
        details: [
          { p: "Cada saída para um endereço que não é seu conta como venda (ou troca). O ganho é o valor no dia menos o custo médio. Se você vendeu por outro valor, toque em “Informar quanto recebeu”: o lucro e o imposto passam a usar esse valor. Se a saída foi para a sua própria conta numa corretora, marque como “não foi venda”." },
          { p: "Nos períodos de preço médio (salvos ou na consulta rápida), cada ativo mostra também o valor total vendido/enviado no período e o lucro: esse valor menos quanto aquela quantidade custou ao preço médio de compra do período. Ex.: comprou por US$ 1.647 e vendeu tudo por US$ 1.965 → lucro de US$ 318." },
          { list: [
            "Até R$ 35 mil vendidos no mês (somando todas as criptos), o ganho é isento.",
            "Acima disso, o ganho do mês é tributado de 15% a 22,5%, e o DARF (código 4600) vence no último dia útil do mês seguinte.",
            "Corretoras no exterior seguem outra regra e não entram nesse cálculo.",
          ] },
        ],
      },
      {
        id: "imposto-de-renda",
        title: "Imposto de Renda",
        where: "Investir → Imposto de Renda",
        quick: [
          "Um resumo do ano para preencher a declaração: bens, rendimentos, dívidas e DARFs.",
        ],
        details: [
          { p: "Mostra a situação em 31/12 de ações, cripto, bens, reserva e financiamentos com os códigos da declaração, os rendimentos isentos e tributáveis e os meses com imposto a pagar. É um apoio para conferência: confira sempre com os informes dos bancos e corretoras." },
        ],
      },
    ],
  },
  {
    title: "Compartilhar",
    topics: [
      {
        id: "espaco-familiar",
        title: "Espaço familiar",
        where: "Seletor de espaço no topo",
        quick: [
          "Crie um espaço (ex.: Letícia & Pierre) e convide quem divide as contas.",
          "Cada pessoa vê o espaço inteiro; seu espaço pessoal continua só seu.",
          "As contas do grupo em que você é o titular aparecem também no seu Pessoal, com os ganhos e gastos.",
          "Quer que uma conta pessoal apareça no grupo? Em Configurações → Contas, use \"Mostrar também em um grupo\".",
        ],
        details: [
          { p: "Contas, metas e planejamento ficam no espaço onde foram criados. Indique o titular de cada conta para o painel mostrar quem ganhou e quem gastou." },
          { list: [
            "Uma conta é uma só, mesmo aparecendo em vários lugares: os mesmos lançamentos e o mesmo saldo. Nada é copiado, então nada duplica.",
            "Conta do grupo com você de titular: aparece no seu Pessoal e entra no seu painel, orçamentos, metas e Economia. Conta conjunta aparece só no Pessoal do titular, para não contar duas vezes.",
            "Conta pessoal compartilhada: aparece nos grupos que você escolher (pode ser mais de um). Quem está no grupo vê tudo dela e pode categorizar, corrigir e apagar lançamentos; a mudança vale nos dois lugares.",
            "Só o titular escolhe onde a conta aparece. Nome, tipo e titular só mudam no espaço onde a conta foi criada.",
            "Saiu do grupo? As suas contas pessoais deixam de aparecer lá, e as contas que moram no grupo saem do seu Pessoal.",
            "Caixinhas valem só para as contas do próprio espaço.",
          ] },
        ],
      },
      {
        id: "divisoes",
        title: "Dividir despesas com amigos",
        where: "Mais → Divisões",
        quick: [
          "Crie um grupo (viagem, república), lance as despesas e veja quem deve para quem.",
          "Amigos entram por um link de convite (criando uma conta grátis, se ainda não têm).",
        ],
        details: [
          { p: "Cada despesa pode ser dividida entre todos ou entre algumas pessoas, e um participante pode representar mais de uma pessoa (ex.: um casal). O Porquinho mostra o saldo de cada um e quem deve pagar quanto para quem; os acertos são registrados como pagamentos." },
        ],
      },
    ],
  },
  {
    title: "Conta e privacidade",
    topics: [
      {
        id: "notificacoes",
        title: "Notificações",
        where: "Configurações → Notificações",
        quick: [
          "Ative os avisos no celular e, se quiser, por e-mail.",
          "Cada aviso chega uma vez só, de manhã.",
        ],
        details: [
          { p: "Avisos de vencimentos na véspera, extratos atrasados, orçamentos perto do limite e caixinhas por guardar. No iPhone, os avisos exigem o app instalado na tela de início." },
        ],
      },
      {
        id: "privacidade",
        title: "Privacidade e seus dados",
        where: "Configurações → Privacidade",
        quick: [
          "Os arquivos do banco são lidos e descartados; só os lançamentos ficam.",
          "Você pode baixar todos os seus dados ou excluir a conta a qualquer momento.",
          "O responsável se compromete a nunca abrir seus dados financeiros.",
        ],
        details: [
          { p: "O Porquinho é gratuito, sem fins lucrativos e de código aberto (github.com/pierresousa/porquinho). Se preferir que ninguém além de você tenha acesso técnico aos dados, dá para hospedar a sua própria cópia, em serviços gratuitos na internet ou no seu computador: o passo a passo está no README do repositório." },
          { p: "O Porquinho não pede senha do banco. Cripto usa só endereços públicos. Os dados ficam num banco hospedado no Neon, com cópia de segurança semanal criptografada. Os detalhes estão na Política de privacidade." },
        ],
      },
    ],
  },
];

export const HELP_TOPICS = HELP.flatMap((g) => g.topics);
