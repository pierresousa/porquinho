"use client";

import { useState, type ChangeEvent } from "react";

import { Alert, Button, Card, Field } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { formatBRL, formatShortDate, parseAmount } from "@/lib/format";
import { previewFinancingImport, useCommitFinancingImport } from "@/lib/queries";
import type { FinancingImportPreview } from "@/lib/types";

/** Lê o extrato do financiamento (só em memória, no servidor), mostra o que encontrou e grava ao confirmar. */
export function FinancingImport({ onDone, onCancel }: { onDone: (id: string) => void; onCancel: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [password, setPassword] = useState("");
  const [needsPassword, setNeedsPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<FinancingImportPreview | null>(null);
  const [name, setName] = useState("");
  const [index, setIndex] = useState("");
  const [fees, setFees] = useState("");
  const [target, setTarget] = useState<"update" | "new">("update");
  const commit = useCommitFinancingImport();

  async function read(selected: File, pass?: string) {
    setLoading(true);
    setError(null);
    try {
      const p = await previewFinancingImport(selected, pass);
      setPreview(p);
      setName(p.match_name ?? p.suggested_name);
      setIndex(p.index_monthly_pct.replace(".", ","));
      setFees(p.monthly_fees.replace(".", ","));
      setTarget(p.match_id ? "update" : "new");
      setNeedsPassword(false);
    } catch (err) {
      if (err instanceof ApiError && err.status === 423) {
        setNeedsPassword(true);
        setError(pass ? err.message : null);
      } else {
        setError(err instanceof ApiError ? err.message : "Não foi possível ler o arquivo.");
      }
    } finally {
      setLoading(false);
    }
  }

  function onFile(e: ChangeEvent<HTMLInputElement>) {
    const selected = e.target.files?.[0] ?? null;
    setFile(selected);
    setPreview(null);
    setPassword("");
    setNeedsPassword(false);
    if (selected) void read(selected);
  }

  async function confirm() {
    if (!preview) return;
    setError(null);
    const indexValue = Number(index.replace(",", "."));
    const feesValue = parseAmount(fees) ?? 0;
    if (!Number.isFinite(indexValue)) {
      setError("Índice mensal inválido.");
      return;
    }
    try {
      const result = await commit.mutateAsync({
        financing_id: target === "update" ? preview.match_id : null,
        name: name.trim() || preview.suggested_name,
        index_monthly_pct: indexValue.toFixed(4),
        monthly_fees: feesValue.toFixed(2),
        contract: preview.contract,
      });
      onDone(result.financing_id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  }

  const c = preview?.contract;
  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Importar extrato do financiamento</h2>
          <p className="mt-0.5 text-sm text-zinc-500">
            PDF “Evolução do saldo devedor” do Sicoob ou “Demonstrativo de Evolução - Habitação” da Caixa. O arquivo é lido só em memória e descartado; nome, CPF e
            endereço não são guardados.
          </p>
        </div>
        <button type="button" onClick={onCancel} className="shrink-0 text-sm text-zinc-500">
          Cancelar
        </button>
      </div>

      <div className="mt-4 space-y-3">
        <label className="block">
          <span className="sr-only">Arquivo PDF</span>
          <input
            type="file"
            accept="application/pdf,.pdf"
            onChange={onFile}
            className="block w-full text-sm text-zinc-600 file:mr-3 file:rounded-xl file:border-0 file:bg-brand-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-brand-700"
          />
        </label>
        {loading && <p className="text-sm text-zinc-500">Lendo o extrato…</p>}
        {needsPassword && file && (
          <form
            className="flex items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              void read(file, password);
            }}
          >
            <div className="flex-1">
              <Field id="fin-password" label="Senha do PDF" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
            </div>
            <Button type="submit" loading={loading} disabled={!password}>
              Abrir
            </Button>
          </form>
        )}
        {error && <Alert>{error}</Alert>}

        {preview && c && (
          <div className="space-y-3 rounded-xl bg-zinc-50 p-3.5">
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-3">
              <div>
                <dt className="text-xs text-zinc-500">Valor financiado</dt>
                <dd className="font-medium">{formatBRL(c.principal)}</dd>
              </div>
              <div>
                <dt className="text-xs text-zinc-500">Juros</dt>
                <dd className="font-medium">{Number(c.annual_rate).toFixed(2).replace(".", ",")}% a.a.{c.index_name ? ` + ${c.index_name}` : ""}</dd>
              </div>
              <div>
                <dt className="text-xs text-zinc-500">Prazo · sistema</dt>
                <dd className="font-medium">{c.term_months} meses · {c.system === "sac" ? "SAC" : "Price"}</dd>
              </div>
              <div>
                <dt className="text-xs text-zinc-500">Saldo devedor</dt>
                <dd className="font-medium">{preview.current_balance ? formatBRL(preview.current_balance) : "—"}</dd>
              </div>
              <div>
                <dt className="text-xs text-zinc-500">Prestações lidas</dt>
                <dd className="font-medium">{preview.installments_found} ({preview.paid_found} pagas)</dd>
              </div>
              <div>
                <dt className="text-xs text-zinc-500">Amortizações extras</dt>
                <dd className="font-medium">{preview.extras_found}</dd>
              </div>
              {c.first_due && (
                <div>
                  <dt className="text-xs text-zinc-500">1ª prestação</dt>
                  <dd className="font-medium">{formatShortDate(c.first_due)}/{c.first_due.slice(0, 4)}</dd>
                </div>
              )}
            </dl>

            {preview.warnings.length > 0 && (
              <ul className="space-y-1 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
                {preview.warnings.map((w) => (
                  <li key={w}>▲ {w}</li>
                ))}
              </ul>
            )}

            {preview.match_id && (
              <fieldset className="space-y-1 text-sm">
                <legend className="text-xs font-medium text-zinc-600">Já existe “{preview.match_name}” parecido</legend>
                <label className="flex items-center gap-2">
                  <input type="radio" checked={target === "update"} onChange={() => setTarget("update")} className="accent-brand-600" />
                  Atualizar esse financiamento (recomendado)
                </label>
                <label className="flex items-center gap-2">
                  <input type="radio" checked={target === "new"} onChange={() => setTarget("new")} className="accent-brand-600" />
                  Criar outro
                </label>
              </fieldset>
            )}

            <div className="grid gap-3 sm:grid-cols-3">
              <Field id="fin-name" label="Nome" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
              <Field
                id="fin-index"
                label={`${c.index_name ?? "Índice"} estimada (% ao mês)`}
                hint="Média dos últimos meses do extrato."
                inputMode="decimal"
                value={index}
                onChange={(e) => setIndex(e.target.value)}
              />
              <Field
                id="fin-fees"
                label="Seguros e taxas por mês (R$)"
                hint="MIP + DFI + taxa da última prestação."
                inputMode="decimal"
                value={fees}
                onChange={(e) => setFees(e.target.value)}
              />
            </div>
            <Button type="button" onClick={confirm} loading={commit.isPending}>
              {target === "update" && preview.match_id ? "Atualizar financiamento" : "Salvar financiamento"}
            </Button>
          </div>
        )}
      </div>
    </Card>
  );
}
