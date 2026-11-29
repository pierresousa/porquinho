import type { Metadata } from "next";
import Link from "next/link";

import { CONTROLLER, Contact, LegalPage } from "@/components/landing/legal-page";

export const metadata: Metadata = {
  title: "Termos de uso",
  description: "As regras para usar o Porquinho Finance.",
  alternates: { canonical: "/termos" },
};

export default function TermsPage() {
  return (
    <LegalPage
      title="Termos de uso"
      intro={
        <p>
          <strong>Resumo:</strong> o Porquinho é uma ferramenta gratuita para organizar suas finanças. Seus dados ficam
          guardados no Neon, sob controle de {CONTROLLER}, e não são vendidos nem divulgados. Os cálculos ajudam a
          decidir, mas não substituem um contador ou um assessor de investimentos.
        </p>
      }
    >
      <p>
        Ao criar uma conta ou usar o Porquinho, você concorda com estes termos e com a{" "}
        <Link href="/privacidade">política de privacidade</Link>. Se não concordar, não use o serviço.
      </p>

      <h2 id="servico">1. O que é o Porquinho</h2>
      <p>
        O Porquinho é uma aplicação web de organização financeira pessoal e familiar, mantida por {CONTROLLER}. Ele lê
        extratos e faturas que você envia, organiza os lançamentos em categorias, mostra relatórios, metas e simulações,
        e acompanha investimentos (reserva, ações, FIIs e criptomoedas) a partir de dados que você informa ou de
        endereços públicos.
      </p>

      <h2 id="dados">2. Seus dados e quem os controla</h2>
      <ul>
        <li>
          As informações que você envia são armazenadas num banco de dados hospedado no <strong>Neon</strong>{" "}
          (neon.com), sob controle exclusivo de {CONTROLLER}.
        </li>
        <li>
          Os dados <strong>não são vendidos, alugados nem divulgados</strong> a terceiros e não são usados para
          publicidade.
        </li>
        <li>
          Os arquivos de extrato não são guardados: só os lançamentos extraídos deles.
        </li>
        <li>
          O responsável tem acesso técnico ao banco de dados. Esse acesso é usado apenas para manutenção, suporte a
          pedidos seus ou cumprimento de obrigação legal.
        </li>
        <li>
          Os detalhes, incluindo os dados recebidos no login com o Google e os serviços que ajudam a operar o
          Porquinho, estão na <Link href="/privacidade">política de privacidade</Link>.
        </li>
      </ul>

      <h2 id="conta">3. Sua conta</h2>
      <ul>
        <li>Você deve ter 18 anos ou mais, ou usar o Porquinho com autorização do responsável legal.</li>
        <li>Informe um e-mail que seja seu e mantenha sua senha em segredo. Você responde pelo que é feito na sua conta.</li>
        <li>Se suspeitar de acesso indevido, troque a senha em Configurações: isso encerra as sessões nos outros aparelhos.</li>
      </ul>

      <h2 id="uso">4. Uso permitido</h2>
      <ul>
        <li>
          Envie apenas extratos e dados seus ou de pessoas que autorizaram você (por exemplo, quem divide o orçamento da
          casa com você).
        </li>
        <li>
          Ao convidar alguém para um grupo, essa pessoa passa a ver os dados do grupo. Convide só quem deve ter esse
          acesso. Convites para divisões de despesas dão acesso apenas à divisão.
        </li>
        <li>
          Não tente acessar dados de outras pessoas, sobrecarregar o serviço, burlar limites de segurança ou usar o
          Porquinho para atividades ilegais.
        </li>
      </ul>

      <h2 id="nao-e-consultoria">5. Não é consultoria financeira nem fiscal</h2>
      <p>
        Categorias, projeções, simulações, preço médio, cálculo de imposto sobre ações e a análise gráfica do Bitcoin
        (incluindo pontos potenciais de compra e venda) são <strong>estimativas automáticas</strong>, que dependem da
        qualidade dos extratos e de cotações de fontes públicas. Eles não são recomendação de investimento, de compra
        ou de venda. Confira valores importantes, especialmente os da declaração de Imposto de Renda, com um contador
        ou com os documentos oficiais da sua corretora e do seu banco.
      </p>

      <h2 id="disponibilidade">6. Disponibilidade</h2>
      <p>
        O Porquinho é oferecido gratuitamente e &ldquo;no estado em que se encontra&rdquo;. O serviço roda em
        infraestrutura que pode ficar lenta ou fora do ar, e funcionalidades podem mudar ou ser descontinuadas. Leitura
        de extratos depende do formato de cada banco, que pode mudar sem aviso. Guarde os extratos originais com você e,
        de tempos em tempos, baixe um backup em Configurações.
      </p>

      <h2 id="responsabilidade">7. Limite de responsabilidade</h2>
      <p>
        Na medida permitida pela lei, o responsável pelo Porquinho não responde por decisões financeiras tomadas com
        base nas informações exibidas, por erros vindos de extratos ou de fontes de cotação, nem por indisponibilidade
        temporária do serviço. Isso não afasta direitos que a lei garante a você, como os do Código de Defesa do
        Consumidor e da LGPD.
      </p>

      <h2 id="encerramento">8. Encerramento</h2>
      <p>
        Você pode parar de usar o Porquinho e excluir a conta a qualquer momento, em Configurações → Privacidade e seus
        dados. Contas usadas
        em violação a estes termos podem ser suspensas. Se o Porquinho for encerrado, você será avisado com
        antecedência de pelo menos 30 dias para pedir uma cópia dos seus dados.
      </p>

      <h2 id="mudancas">9. Mudanças nestes termos</h2>
      <p>
        Mudanças importantes serão avisadas no app ou por e-mail antes de valer. Continuar usando o Porquinho depois
        disso significa concordar com a nova versão.
      </p>

      <h2 id="lei">10. Lei aplicável</h2>
      <p>
        Estes termos seguem as leis do Brasil. Fica eleito o foro do domicílio do usuário para resolver qualquer
        questão.
      </p>

      <h2 id="contato">11. Contato</h2>
      <p>
        Dúvidas sobre estes termos podem ser enviadas <Contact />.
      </p>
    </LegalPage>
  );
}
