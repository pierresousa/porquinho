"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Alert, Button, SecondaryButton } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { formatBRL, formatShortDate } from "@/lib/format";
import type { B3Import } from "@/lib/types";

const KIND_LABEL: Record<B3Import["rows"][number]["kind"], string> = {
  buy: "Compra", sell: "Venda", split: "Desdobro", bonus: "Bonificação",
  dividendo: "Dividendo", jcp: "JCP", rendimento: "Rendimento",
};

async function send(file: File, dryRun: boolean) {
  return api<B3Import>(`/stocks/import-b3?dry_run=${dryRun}`, {
    method: "POST",
    body: await file.arrayBuffer(),
    headers: { "Content-Type": "application/octet-stream" },
  });
}

export function B3Import({ onDone }: { onDone: () => void }) {
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<B3Import | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  async function run(dryRun: boolean, f = file) {
    if (!f) return;
    setBusy(true);
    setError(null);
    try {
      const result = await send(f, dryRun);
      if (dryRun) setPreview(result);
      else {
        await qc.invalidateQueries({ queryKey: ["stocks"] });
        await qc.invalidateQueries({ queryKey: ["tax-report"] });
        setDone(`${result.new_trades} operação(ões) e ${result.new_incomes} provento(s) importados.`);
        setPreview(null);
        setFile(null);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível ler a planilha.");
    } finally {
      setBusy(false);
    }
  }

  const nothingNew = preview && preview.new_trades + preview.new_incomes === 0;

  return (
    <div className="mt-4 space-y-3 rounded-xl bg-zinc-50 p-3.5">
      <p className="text-sm font-medium">Importar da B3</p>
      <p className="text-xs text-zinc-600">
        Na Área do Investidor (investidor.b3.com.br), vá em Extrato e baixe a planilha de <strong>Negociação</strong>{" "}
        (compras e vendas) e a de <strong>Movimentação</strong> (dividendos, JCP, rendimentos, desdobros e
        bonificações). Envie uma de cada vez, começando pela de negociação. O arquivo é lido só em memória.
      </p>
      {error && <Alert>{error}</Alert>}
      {done && <p className="text-sm text-emerald-700">{done}</p>}
      <input
        type="file"
        accept=".xlsx,.csv"
        aria-label="Planilha da B3"
        onChange={(e) => {
          const f = e.target.files?.[0] ?? null;
          setFile(f);
          setPreview(null);
          setDone(null);
          if (f) run(true, f);
        }}
        className="block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-white file:px-3 file:py-1.5 file:text-sm file:font-medium"
      />
      {busy && !preview && <p className="text-xs text-zinc-500">Lendo a planilha…</p>}
      {preview && (
        <>
          <p className="text-sm text-zinc-700">
            Planilha de {preview.file_kind === "negociacao" ? "negociação" : "movimentação"}:{" "}
            <strong>{preview.new_trades}</strong> operação(ões) e <strong>{preview.new_incomes}</strong> provento(s) novos
            {preview.duplicates > 0 && `, ${preview.duplicates} já registrados`}.
          </p>
          {Object.keys(preview.ignored).length > 0 && (
            <p className="text-xs text-zinc-500">
              Ignorados: {Object.entries(preview.ignored).map(([k, n]) => `${k} (${n})`).join(", ")}.
            </p>
          )}
          {preview.error && <Alert>{preview.error}</Alert>}
          <ul className="max-h-64 divide-y divide-zinc-200 overflow-y-auto rounded-lg bg-white px-3 text-sm">
            {preview.rows.map((r, i) => (
              <li key={i} className={`flex items-baseline justify-between gap-3 py-1.5 ${r.duplicate ? "text-zinc-400" : ""}`}>
                <span>
                  {formatShortDate(r.date)} · {KIND_LABEL[r.kind]} {r.ticker}
                  {r.quantity && r.kind !== "dividendo" && ` · ${Number(r.quantity).toLocaleString("pt-BR")}`}
                  {r.duplicate && " · já registrado"}
                </span>
                {r.amount && <span className="tabular-nums">{formatBRL(r.amount)}</span>}
              </li>
            ))}
          </ul>
        </>
      )}
      <div className="flex gap-2">
        <Button type="button" loading={busy && !!preview} disabled={!preview || !!preview.error || !!nothingNew}
          onClick={() => run(false)}>
          Importar
        </Button>
        <SecondaryButton type="button" onClick={onDone}>Fechar</SecondaryButton>
      </div>
    </div>
  );
}
