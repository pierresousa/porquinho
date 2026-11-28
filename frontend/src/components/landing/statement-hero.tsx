/**
 * O "momento" da página: um extrato cru, do jeito que o banco manda, ganhando categoria
 * linha a linha. Uma única animação de entrada; com movimento reduzido, já aparece pronto.
 */
const ROWS: { raw: string; amount: string; category: string; tone: "spend" | "income" | "save" }[] = [
  { raw: "PIX RECEBIDO EMPRESA LTDA", amount: "+ 6.480,00", category: "Salário", tone: "income" },
  { raw: "PAG*IFOOD 0311", amount: "− 58,90", category: "Delivery", tone: "spend" },
  { raw: "SUPERMERC BOM PRECO", amount: "− 412,37", category: "Mercado", tone: "spend" },
  { raw: "UBER *TRIP HELP.UBER", amount: "− 23,40", category: "Transporte", tone: "spend" },
  { raw: "ENEL CE 11/2026", amount: "− 187,22", category: "Contas fixas", tone: "spend" },
  { raw: "APLICACAO RESERVA", amount: "− 800,00", category: "Reserva", tone: "save" },
];

const TONE = {
  income: "bg-mint/12 text-mint ring-mint/25",
  spend: "bg-brand-100 text-brand-800 ring-brand-300/60",
  save: "bg-coin/20 text-plum ring-coin/50",
};

export function StatementHero() {
  return (
    <figure className="relative mx-auto w-full max-w-md" aria-label="Exemplo: linhas de um extrato sendo categorizadas">
      <div className="statement-paper relative rounded-t-2xl bg-white px-5 pb-8 pt-5 shadow-[0_30px_60px_-30px_rgba(43,15,30,0.45)] ring-1 ring-plum/10 sm:px-6">
        <div className="flex items-baseline justify-between border-b border-dashed border-plum/20 pb-3">
          <p className="font-display text-base font-bold text-plum">Extrato · novembro</p>
          <p className="text-xs text-plum/50">conta corrente</p>
        </div>
        <ul className="divide-y divide-plum/8">
          {ROWS.map((row, i) => (
            <li key={row.raw} className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1.5 py-2.5">
              <span className="truncate text-[13px] tracking-wide text-plum/55 [font-variant-numeric:tabular-nums]">{row.raw}</span>
              <span className={`text-right text-sm font-semibold tabular-nums ${row.tone === "income" ? "text-mint" : "text-plum"}`}>
                {row.amount}
              </span>
              <span
                className={`chip-in col-span-2 w-fit rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${TONE[row.tone]}`}
                style={{ animationDelay: `${600 + i * 260}ms` }}
              >
                {row.category}
              </span>
            </li>
          ))}
        </ul>
        <div className="chip-in mt-4 rounded-xl bg-plum px-4 py-3 text-white" style={{ animationDelay: "2300ms" }}>
          <div className="flex items-baseline justify-between">
            <p className="text-sm text-white/75">Sobrou no mês</p>
            <p className="font-display text-2xl font-bold tabular-nums">R$ 1.240</p>
          </div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/15" aria-hidden="true">
            <div className="meter-fill h-full rounded-full bg-coin" style={{ width: "82%" }} />
          </div>
          <p className="mt-1.5 text-xs text-white/70">82% da meta de economia de novembro</p>
        </div>
      </div>
    </figure>
  );
}
