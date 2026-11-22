/** PDF mínimo com um extrato sintético no layout do Sicoob (dados inventados). */

const LINES = [
  "BANCOOB S/A - BANCOOB S/A Sistema de Controle de Credito Imobiliario - 9.84",
  "A2111RO - EVOLUCAO DE SALDO DEVEDOR TEORICO (SDT) - PRINCIPAL -",
  "Data Assinatura : 5/Jan/2026 Plano : GEN/TP TTaxa : Categoria :",
  "Venc. 1a. Prest.: 10/Fev/2026 Prazo : 120 MReaj/Per : 7/ 1 M.Dissidio : 6",
  "Valor Financ. : 100.000,00 Juros : 12.00000000% Ind.Reaj : TR Carencia : 30",
  "Valor Avaliacao : 150.000,00 CES : 1.000",
  "CET : 13.1000 % PA :",
  "10/02/26 12.000 100,00",
  "100.100,00 1.001000",
  "10/02/26 001/120 12.000 1.535,72 533,72 100,00 1.001,00 633,72 20,00 30,00 25,00 0,00 0,00",
  "1.610,72 99.466,28 10/02/26 1.610,72",
  "10/03/26 12.000 99,47",
  "99.565,75 1.001000",
  "10/03/26 002/120 12.000 1.535,13 538,03 99,47 995,66 637,50 20,00 30,00 25,00 0,00 0,00",
  "1.610,13 98.928,25 12/03/26 1.610,13",
];

export function sicoobPdf(): Buffer {
  const esc = (t: string) => t.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
  const stream = ["BT", "/F1 7 Tf", "9 TL", "20 820 Td", ...LINES.map((l) => `(${esc(l)}) Tj T*`), "ET"].join("\n");
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
  ];
  let out = "%PDF-1.4\n";
  const offsets: number[] = [];
  objects.forEach((obj, i) => {
    offsets.push(out.length);
    out += `${i + 1} 0 obj\n${obj}\nendobj\n`;
  });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (const off of offsets) out += `${String(off).padStart(10, "0")} 00000 n \n`;
  out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out, "latin1");
}
