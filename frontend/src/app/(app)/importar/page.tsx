import { ComingSoon } from "@/components/ui";

export default function ImportPage() {
  return (
    <ComingSoon title="Importar extrato" phase="Fase 3">
      Envie extratos e faturas do Nubank e do Itaú (CSV, OFX ou PDF). O arquivo é lido só em
      memória e descartado logo em seguida: guardamos apenas as transações que você confirmar.
    </ComingSoon>
  );
}
