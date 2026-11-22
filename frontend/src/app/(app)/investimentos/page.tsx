import { Card, PageHeader } from "@/components/ui";

const SECTIONS = [
  {
    title: "Reserva de emergência",
    badge: "Fase 8",
    text: "Meta em meses de despesa média e acompanhamento do progresso.",
  },
  {
    title: "Ações",
    badge: "Em breve",
    text: "Espaço reservado para a carteira de ações.",
  },
  {
    title: "Criptomoedas",
    badge: "Fases 9–10",
    text: "Carteiras Bitcoin e EVM (Ethereum, Base, Arbitrum, Polygon, BNB Chain), preço médio e análise gráfica.",
  },
];

export default function InvestmentsPage() {
  return (
    <>
      <PageHeader title="Investimentos" />
      <div className="grid gap-3 md:grid-cols-3">
        {SECTIONS.map((section) => (
          <Card key={section.title}>
            <div className="flex items-start justify-between gap-2">
              <h2 className="text-base font-semibold">{section.title}</h2>
              <span className="shrink-0 rounded-full bg-brand-50 px-2 py-0.5 text-xs font-semibold text-brand-700">
                {section.badge}
              </span>
            </div>
            <p className="mt-2 text-sm text-zinc-500">{section.text}</p>
          </Card>
        ))}
      </div>
    </>
  );
}
