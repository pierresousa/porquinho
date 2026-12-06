import type { Metadata } from "next";

import { CONTROLLER, Contact, LegalPage } from "@/components/landing/legal-page";

export const metadata: Metadata = {
  title: "Política de privacidade",
  description: "Quais dados o Porquinho Finance guarda, onde ficam, quem tem acesso e como pedir a exclusão.",
  alternates: { canonical: "/privacidade" },
};

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Política de privacidade"
      updatedAt="5 de dezembro de 2026"
      intro={
        <>
          <p>
            <strong>Resumo:</strong> o Porquinho guarda os lançamentos dos seus extratos, nunca os arquivos. Os dados
            ficam num banco de dados hospedado no <strong>Neon</strong>, sob controle de {CONTROLLER}, responsável pelo
            Porquinho. Eles <strong>não são vendidos, não alimentam anúncios e não são repassados</strong> a ninguém.
          </p>
          <p className="mt-3">
            <strong>{CONTROLLER} se compromete a nunca abrir, ler ou consultar os seus dados financeiros.</strong> Os
            dados não são criptografados de ponta a ponta, então o acesso técnico ao banco existe; o compromisso é não
            usá-lo para olhar o que é seu. As únicas exceções estão descritas em{" "}
            <a href="#compromisso" className="font-medium text-brand-700 underline underline-offset-2">
              Compromisso de não acessar seus dados
            </a>
            .
          </p>
        </>
      }
    >
      <p>
        Esta política segue a Lei Geral de Proteção de Dados (LGPD, Lei nº 13.709/2018) e explica o que acontece com
        as informações de quem usa o Porquinho.
      </p>

      <h2 id="responsavel">Quem é o responsável</h2>
      <p>
        O controlador dos dados é <strong>{CONTROLLER}</strong>, pessoa física que desenvolve e mantém o Porquinho.
        Dúvidas e pedidos sobre seus dados podem ser feitos <Contact />. Como agente de tratamento de pequeno porte
        (Resolução CD/ANPD nº 2/2022), o Porquinho não tem um encarregado (DPO) nomeado: esse canal cumpre o papel de
        atendimento aos titulares.
      </p>

      <h2 id="compromisso">Compromisso de não acessar seus dados</h2>
      <p>
        {CONTROLLER} tem acesso técnico ao banco de dados porque mantém o serviço. Mesmo assim, assume publicamente o
        compromisso de <strong>nunca abrir, ler, consultar, copiar ou analisar os dados financeiros de quem usa o
        Porquinho</strong>: lançamentos, descrições, valores, saldos, contas, faturas, investimentos, endereços de
        carteiras, objetivos, divisões e qualquer outro dado que você registre.
      </p>
      <p>Na prática, isso quer dizer:</p>
      <ul>
        <li>
          <strong>Manutenção sem olhar o conteúdo.</strong> Atualizações do banco, backups e correções de erro são
          feitos por rotinas automáticas, sem abrir os registros de ninguém. Os registros de erro não levam dados
          pessoais.
        </li>
        <li>
          <strong>Só números agregados.</strong> Os únicos números calculados sobre o uso são totais que não
          identificam ninguém, como a quantidade de pessoas ativas mostrada na página inicial.
        </li>
        <li>
          <strong>Backups trancados.</strong> As cópias de segurança são criptografadas e só são abertas para
          recuperar o serviço depois de uma falha, nunca para consultar dados.
        </li>
        <li>
          <strong>Exceções, sempre limitadas:</strong>
          <ul>
            <li>
              <strong>Quando você pedir.</strong> Se você pedir ajuda com um problema que só dá para resolver olhando um
              dado seu, ele só é acessado com a sua autorização por escrito, apenas no que você indicar, e você é
              avisado do que foi feito.
            </li>
            <li>
              <strong>Ordem judicial ou obrigação legal.</strong> Nesse caso, o acesso se limita ao que a ordem exige e
              você é avisado, quando a lei permitir.
            </li>
          </ul>
        </li>
      </ul>
      <p>
        Descumprir esse compromisso viola esta política. Se desconfiar de qualquer acesso indevido, fale conosco{" "}
        <Contact />; você também pode baixar seus dados ou excluir sua conta a qualquer momento, em Configurações. O
        código do Porquinho é aberto, em{" "}
        <a href="https://github.com/pierresousa/porquinho" className="font-medium text-brand-700 underline underline-offset-2">
          github.com/pierresousa/porquinho
        </a>
        , para quem quiser conferir como os dados são tratados.
      </p>

      <h2 id="dados">Quais dados guardamos</h2>
      <h3>Da sua conta</h3>
      <ul>
        <li>Nome e e-mail.</li>
        <li>
          Senha, guardada só como resumo Argon2 (um código que não permite descobrir a senha). Quem entra com o Google
          não tem senha no Porquinho.
        </li>
        <li>
          Sessões abertas: data de criação, validade e o tipo de navegador, para você ver e desconectar aparelhos em
          Configurações. Sessões vencidas são apagadas depois de 30 dias.
        </li>
        <li>Data e versão em que você aceitou estes termos e esta política.</li>
      </ul>

      <h3>Da sua vida financeira, o que você mesmo envia ou cadastra</h3>
      <ul>
        <li>Lançamentos dos extratos e faturas: data, descrição, valor, conta de origem e categoria.</li>
        <li>Contas (banco e apelido), categorias, regras de classificação, metas de economia e contas fixas.</li>
        <li>Salário e promessas de salário usadas no simulador de compras.</li>
        <li>Reserva de emergência, operações com ações e FIIs, proventos e períodos de preço médio.</li>
        <li>
          Endereços <strong>públicos</strong> de carteiras cripto e as movimentações públicas dessas carteiras.
        </li>
        <li>
          Dados financeiros de financiamentos (valor, prazo, taxa, parcelas). O nome, CPF, endereço e número do
          contrato que aparecem no PDF <strong>não</strong> são guardados.
        </li>
        <li>Divisões de despesas: nomes dos participantes e acompanhantes, despesas e pagamentos entre vocês.</li>
        <li>
          <strong>Sugestões do Perguntar (opcional).</strong> Só se você tocar em “Enviar esta pergunta” ou “Resposta
          errada?”: guardamos o texto da pergunta (e o comentário, se escrever) com os números trocados por “#” e sem
          nenhuma ligação com a sua conta. Quem mantém o Porquinho lê essas frases para ensinar novos jeitos de
          perguntar. Por não estarem ligadas a você, não aparecem na exportação dos seus dados.
        </li>
        <li>
          <strong>Open Finance (opcional).</strong> Se você conectar o Meu Pluggy, guardamos o Client ID e o Client
          Secret da <em>sua</em> aplicação no Pluggy <strong>criptografados</strong> (AES-256, com uma chave que fica só
          no servidor, fora do banco de dados e dos backups), o identificador da conexão, o nome e os 4 últimos dígitos
          de cada conta. A credencial nunca é mostrada de volta nem registrada em logs, só serve para ler os seus
          dados (o Open Finance do Meu Pluggy não faz pagamentos) e é apagada na hora em que você desconecta ou exclui
          a conta. Dos lançamentos, guardamos o mesmo que numa importação de extrato.
        </li>
      </ul>

      <h3>Técnicos</h3>
      <ul>
        <li>
          Endereço IP, usado só na memória do servidor para limitar tentativas de login e de recuperação de senha. O
          Porquinho não grava o IP no banco nem nos registros do servidor. O provedor de hospedagem pode manter
          registros técnicos de acesso por poucos dias, como acontece com qualquer site.
        </li>
        <li>
          Registros de erro, para corrigir falhas. São enviados sem dados pessoais (sem IP, e-mail ou conteúdo dos
          lançamentos).
        </li>
        <li>
          Se você ativar as notificações num aparelho, o endereço de entrega que o navegador gera (do serviço de
          notificações do Google, Apple ou Mozilla). Ele não identifica você e é apagado ao desativar.
        </li>
        <li>
          No seu navegador: um cookie de sessão (para manter você conectado) e duas preferências no armazenamento local
          (o espaço escolhido e a moeda da aba de cripto), além de uma cópia dos últimos resumos exibidos
          (patrimônio, investimentos, painel) para as telas abrirem na hora — ela fica só neste navegador e é
          apagada ao sair da conta. Não usamos cookies de anúncio nem de rastreamento.
        </li>
      </ul>

      <h2 id="nao-guardamos">O que não guardamos</h2>
      <ul>
        <li>
          <strong>Os arquivos de extrato.</strong> PDFs, CSVs e OFXs são lidos na memória do servidor e descartados
          assim que os lançamentos são extraídos.
        </li>
        <li>Senha do banco, token de acesso bancário ou qualquer acesso direto à sua conta bancária.</li>
        <li>Chave privada ou frase de recuperação (seed) de carteiras cripto. O Porquinho nunca pede isso.</li>
      </ul>

      <h2 id="google">Login com o Google</h2>
      <p>
        Se você entrar com o Google, pedimos apenas as permissões básicas de identificação (<em>openid</em>,{" "}
        <em>email</em> e <em>profile</em>). Com elas, o Google nos informa seu <strong>nome</strong>, seu{" "}
        <strong>e-mail</strong>, se o e-mail foi verificado e um <strong>identificador da sua conta Google</strong>.
        Guardamos o nome, o e-mail e esse identificador para reconhecer você nos próximos acessos.
      </p>
      <p>
        O Porquinho <strong>não</strong> acessa seu Gmail, Google Drive, contatos, agenda, fotos ou qualquer outro dado
        da sua conta Google, e não guarda a foto do perfil. Você pode remover o acesso a qualquer momento em{" "}
        <a href="https://myaccount.google.com/connections" target="_blank" rel="noreferrer">
          myaccount.google.com/connections
        </a>
        . O próprio Google trata os dados do login conforme a{" "}
        <a href="https://policies.google.com/privacy" target="_blank" rel="noreferrer">
          política de privacidade do Google
        </a>
        .
      </p>

      <h2 id="uso">Para que usamos os dados</h2>
      <ul>
        <li>Mostrar seus lançamentos, relatórios, metas, simulações e investimentos.</li>
        <li>Sugerir categorias com base nas suas correções anteriores (o aprendizado é só da sua conta ou do seu grupo).</li>
        <li>
          Enviar e-mails de serviço: recuperação de senha e lembretes de importação (quando a fatura fecha ou o extrato
          do mês já está disponível). Os lembretes podem ser desligados em Configurações. Não enviamos propaganda.
        </li>
        <li>Manter o serviço seguro e corrigir erros.</li>
      </ul>
      <p>
        A base legal é a execução do serviço que você pediu ao criar a conta (art. 7º, V, da LGPD) e, para segurança e
        prevenção de abuso, o legítimo interesse (art. 7º, IX).
      </p>

      <h2 id="onde">Onde os dados ficam e quem participa</h2>
      <p>
        Para funcionar, o Porquinho usa alguns serviços de infraestrutura. Eles processam dados apenas para executar a
        tarefa abaixo e não têm permissão para usá-los para outros fins:
      </p>
      <ul>
        <li>
          <strong>Neon</strong>: o banco de dados onde tudo fica guardado (servidores nos Estados Unidos, região AWS
          us-east-1).
        </li>
        <li>
          <strong>Render</strong>: o servidor que processa os extratos e as contas (Estados Unidos).
        </li>
        <li>
          <strong>Vercel</strong>: hospeda as páginas do site.
        </li>
        <li>
          <strong>Backblaze</strong>: guarda a cópia de segurança semanal, já criptografada (Estados Unidos).
        </li>
        <li>
          <strong>Pluggy</strong>: só se você conectar o Open Finance. O Porquinho usa a credencial que você cadastrou
          para buscar, na sua conta do Meu Pluggy, contas, saldos e lançamentos (Brasil).
        </li>
        <li>
          <strong>Brevo</strong>: envia os e-mails de recuperação de senha e de lembretes (recebe seu nome e e-mail).
        </li>
        <li>
          <strong>Google</strong>: login, se você escolher essa opção.
        </li>
        <li>
          <strong>Sentry</strong>: registros de erro, sem dados pessoais.
        </li>
      </ul>
      <p>
        Para cotações e movimentações de carteiras, o Porquinho consulta fontes públicas (Etherscan, Routescan,
        mempool.space, CoinGecko, Coinbase, Banco Central do Brasil, Yahoo Finance e brapi). Essas consultas levam
        apenas o endereço público da carteira ou o código do ativo, nunca seu nome, e-mail ou valores.
      </p>
      <p>
        Como esses serviços ficam fora do Brasil, há <strong>transferência internacional de dados</strong> (art. 33 da
        LGPD), feita com provedores que adotam práticas de segurança reconhecidas no mercado.
      </p>

      <h2 id="open-finance">Open Finance pelo Meu Pluggy</h2>
      <p>
        É opcional. Quem não conecta o Meu Pluggy não tem nenhum dado enviado ao Pluggy nem recebido dele.
      </p>
      <ul>
        <li>
          <strong>Cada pessoa usa a própria conta.</strong> O Porquinho não tem credencial própria no Pluggy. Você cria a
          sua conta no Meu Pluggy, autoriza seus bancos por lá e cadastra aqui o Client ID e o Client Secret de uma
          aplicação sua. O Pluggy trata os seus dados bancários segundo a política de privacidade dele, na relação
          direta entre você e o Pluggy.
        </li>
        <li>
          <strong>O que o Porquinho recebe:</strong> o nome e os 4 últimos dígitos de cada conta, o saldo, o limite do
          cartão e os lançamentos (data, descrição, valor e parcelas). Os lançamentos ficam guardados como numa
          importação de extrato. Outros campos que o Pluggy possa enviar, como CPF do titular e dados de quem pagou ou
          recebeu um Pix, são descartados.
        </li>
        <li>
          <strong>Como a credencial é protegida:</strong> criptografada com AES-256 antes de ir para o banco de dados,
          com uma chave que fica só no servidor, fora do banco e dos backups. Ela nunca é mostrada de volta, não aparece
          nos registros e só é usada para buscar os seus dados quando você pede ou quando abre o app (uma vez por dia).
        </li>
        <li>
          <strong>Só leitura:</strong> o Porquinho não faz pagamentos nem movimenta nada nas suas contas.
        </li>
        <li>
          <strong>Para encerrar:</strong> Importar → Open Finance → Desconectar apaga a credencial e os vínculos na hora;
          os lançamentos já importados continuam até você apagá-los ou excluir a conta. Você também pode revogar o acesso
          no painel do Pluggy ou no Meu Pluggy.
        </li>
      </ul>

      <h2 id="projeto">Projeto gratuito, aberto e que você pode hospedar</h2>
      <ul>
        <li>
          O Porquinho não tem fins lucrativos e roda em planos gratuitos dos serviços listados acima. Não há anúncios,
          rastreadores de publicidade nem venda de dados.
        </li>
        <li>
          O código é aberto (
          <a href="https://github.com/pierresousa/porquinho" target="_blank" rel="noreferrer">github.com/pierresousa/porquinho</a>
          ) e foi escrito com a ajuda do Claude, uma inteligência artificial da Anthropic. O Porquinho em funcionamento
          não envia seus dados ao Claude nem a nenhuma outra IA.
        </li>
        <li>
          Se preferir que ninguém além de você tenha acesso técnico aos seus dados, você pode hospedar a sua própria
          cópia (nos mesmos serviços gratuitos ou no seu computador). O guia está no repositório. Nesse caso, quem
          hospeda é o responsável pelos dados daquela cópia, e esta política vale só para o endereço
          porquinho-finance.vercel.app.
        </li>
      </ul>

      <h2 id="compartilhamento">Quem mais vê seus dados dentro do Porquinho</h2>
      <ul>
        <li>
          <strong>Ninguém, no seu espaço pessoal.</strong>
        </li>
        <li>
          Num <strong>grupo</strong> (como o orçamento da família), todos os membros convidados veem os dados daquele
          grupo. Os dados do seu espaço pessoal continuam só seus.
        </li>
        <li>
          <strong>Contas que você compartilha:</strong> se você escolher mostrar uma conta pessoal num grupo, os membros
          daquele grupo passam a ver e poder editar os lançamentos, o saldo e os dados dessa conta. Você pode parar de
          compartilhar quando quiser. As contas de um grupo em que você é o titular aparecem também no seu Pessoal,
          visível só para você.
        </li>
        <li>
          Numa <strong>divisão de despesas</strong>, os participantes veem só aquela divisão: nomes, despesas e
          pagamentos. Nunca seus extratos ou outros dados.
        </li>
      </ul>
      <p>
        Fora isso, dados só seriam entregues a terceiros por ordem judicial ou obrigação legal, e você seria avisado
        sempre que a lei permitir.
      </p>

      <h2 id="retencao">Por quanto tempo</h2>
      <p>
        Os dados ficam guardados enquanto sua conta existir. Você pode apagar lançamentos, importações, carteiras e
        outros registros pelo próprio app, e excluir a conta inteira em <strong>Configurações → Privacidade e seus
        dados</strong>. A exclusão é imediata: some a conta, o espaço pessoal e os grupos em que só você participa.
        Grupos com outras pessoas continuam para elas, e nas divisões de despesas seu nome passa a aparecer como
        &ldquo;Conta excluída&rdquo;. As cópias de segurança automáticas do banco expiram sozinhas em até 30 dias.
      </p>

      <h2 id="direitos">Seus direitos</h2>
      <p>Pela LGPD (art. 18), você pode, a qualquer momento:</p>
      <ul>
        <li>
          confirmar se tratamos seus dados e ter acesso a eles: em Configurações, &ldquo;Baixar dados da minha
          conta&rdquo;;
        </li>
        <li>corrigir dados incompletos ou desatualizados (o nome você corrige em Configurações → Perfil);</li>
        <li>excluir a conta e os dados, sozinho, em Configurações;</li>
        <li>
          ter uma cópia dos seus dados: em Configurações você baixa as transações (CSV) ou um backup completo (JSON) a
          qualquer momento;
        </li>
        <li>revogar o login com o Google e tirar dúvidas sobre o uso dos dados.</li>
      </ul>
      <p>
        O que não estiver disponível no app pode ser pedido <Contact />. A resposta vem em até 15 dias. Você também pode reclamar à Autoridade Nacional de
        Proteção de Dados (ANPD).
      </p>

      <h2 id="seguranca">Segurança</h2>
      <ul>
        <li>Toda a comunicação usa conexão criptografada (HTTPS), e o banco aceita só conexões criptografadas.</li>
        <li>Senhas com Argon2, sessões que expiram e limite de tentativas de login.</li>
        <li>Links de recuperação de senha valem 30 minutos e só podem ser usados uma vez.</li>
        <li>Cópia de segurança semanal do banco, criptografada antes de sair do servidor e guardada num serviço
          privado (Backblaze), apagada depois de um ano.</li>
      </ul>
      <p>
        Nenhum sistema é totalmente imune a falhas. Se houver um incidente que possa afetar você, avisaremos e
        comunicaremos a ANPD, como manda a lei.
      </p>

      <h2 id="mudancas">Mudanças nesta política</h2>
      <p>
        Se algo importante mudar, avisaremos no app ou por e-mail antes de a mudança valer. A data no topo desta página
        mostra a versão atual.
      </p>
    </LegalPage>
  );
}
