"use client";

import Link from "next/link";
import { useRef, useState, type DragEvent, type FormEvent } from "react";

import { Alert, Button, Card, Field, SelectField } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { ACCOUNT_TYPE_LABEL } from "@/lib/labels";
import { previewImport, useAccounts } from "@/lib/queries";
import type { ImportPreview } from "@/lib/types";

const ACCEPT = ".csv,.ofx,.pdf,text/csv,application/pdf,application/x-ofx";

export function UploadStep({ onPreview }: { onPreview: (preview: ImportPreview) => void }) {
  const accounts = useAccounts();
  const inputRef = useRef<HTMLInputElement>(null);
  const [accountId, setAccountId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [password, setPassword] = useState("");
  const [needsPassword, setNeedsPassword] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const list = accounts.data ?? [];
  const selected = accountId || list[0]?.id || "";

  function pick(f: File | null | undefined) {
    if (!f) return;
    setFile(f);
    setError(null);
    setNeedsPassword(false);
    setPassword("");
  }

  function onDrop(e: DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    setDragging(false);
    pick(e.dataTransfer.files?.[0]);
  }

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!file || !selected) return;
    setLoading(true);
    setError(null);
    try {
      onPreview(await previewImport(selected, file, password || undefined));
    } catch (err) {
      if (err instanceof ApiError && err.status === 423) {
        setNeedsPassword(true);
        setError(password ? err.message : null);
      } else {
        setError(err instanceof ApiError ? err.message : "Não foi possível ler o arquivo.");
      }
    } finally {
      setLoading(false);
    }
  }

  if (accounts.isSuccess && list.length === 0) {
    return (
      <Card>
        <p className="text-sm text-zinc-600">
          Para importar, cadastre primeiro a conta ou o cartão de onde vem o extrato.
        </p>
        <Link href="/configuracoes#contas" className="mt-3 inline-block text-sm font-semibold text-brand-600">
          Cadastrar conta →
        </Link>
      </Card>
    );
  }

  return (
    <Card>
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error && <Alert>{error}</Alert>}

        <SelectField
          id="import-account"
          label="Para qual conta?"
          value={selected}
          onChange={(e) => setAccountId(e.target.value)}
        >
          {list.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name} — {ACCOUNT_TYPE_LABEL[a.type]}
            </option>
          ))}
        </SelectField>

        <label
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed px-4 py-8 text-center transition ${
            dragging ? "border-brand-400 bg-brand-50" : "border-zinc-300 hover:border-brand-300 hover:bg-zinc-50"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPT}
            className="sr-only"
            onChange={(e) => pick(e.target.files?.[0])}
          />
          <span className="text-3xl" aria-hidden="true">
            📄
          </span>
          {file ? (
            <>
              <span className="max-w-full truncate text-sm font-semibold">{file.name}</span>
              <span className="text-xs text-zinc-500">Toque para trocar o arquivo</span>
            </>
          ) : (
            <>
              <span className="text-sm font-semibold">Escolha ou arraste o extrato</span>
              <span className="text-xs text-zinc-500">CSV, OFX ou PDF · até 5 MB</span>
            </>
          )}
        </label>

        {needsPassword && (
          <Field
            id="import-password"
            label="Senha do PDF"
            type="password"
            autoComplete="off"
            hint="Faturas do Itaú costumam usar os primeiros dígitos do CPF. A senha não é guardada."
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoFocus
          />
        )}

        <Button type="submit" loading={loading} disabled={!file} className="w-full sm:w-auto">
          {loading ? "Lendo o arquivo…" : "Ler extrato"}
        </Button>

        <div className="rounded-xl bg-zinc-50 p-3 text-xs leading-relaxed text-zinc-500">
          <p className="font-medium text-zinc-700">Aceitamos</p>
          <p>Nubank: CSV e PDF da conta e da fatura · Itaú: PDF do extrato e da fatura · Inter: PDF e CSV da conta, PDF da fatura · C6: CSV da fatura · Bradesco, Banco do Brasil, Santander, C6, Sicoob e Caixa: arquivo OFX (no internet banking, procure “exportar extrato” → OFX/Money).</p>
          <p className="mt-2">
            🔒 O arquivo é lido só na memória e descartado na hora. Guardamos apenas os lançamentos que você
            confirmar.
          </p>
        </div>
      </form>
    </Card>
  );
}
