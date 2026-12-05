"use client";

import Link from "next/link";
import { useState } from "react";

import { HistoryCard } from "@/components/imports/history-card";
import { ReviewStep } from "@/components/imports/review-step";
import { UploadStep } from "@/components/imports/upload-step";
import { Card, PageHeader, SecondaryButton } from "@/components/ui";
import type { ImportPreview } from "@/lib/types";

type State =
  | { step: "upload" }
  | { step: "review"; preview: ImportPreview }
  | { step: "done"; imported: number; skipped: number };

export default function ImportPage() {
  const [state, setState] = useState<State>({ step: "upload" });

  return (
    <>
      <PageHeader
        title="Importar extrato"
        subtitle={state.step === "review" ? "Confira antes de salvar" : undefined}
      />
      {state.step === "upload" && (
        <Link
          href="/importar/open-finance"
          className="-mt-2 mb-4 flex items-center justify-between gap-3 rounded-2xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-800 hover:border-brand-300"
        >
          <span><strong>Open Finance:</strong> conecte o Meu Pluggy e seus bancos entram sozinhos, sem baixar extrato.</span>
          <span aria-hidden="true" className="shrink-0 font-semibold">Conectar</span>
        </Link>
      )}

      {state.step === "upload" && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <UploadStep onPreview={(preview) => setState({ step: "review", preview })} />
          <HistoryCard />
        </div>
      )}

      {state.step === "review" && (
        <ReviewStep
          preview={state.preview}
          onCancel={() => setState({ step: "upload" })}
          onDone={(result) => setState({ step: "done", ...result })}
        />
      )}

      {state.step === "done" && (
        <Card className="text-center">
          <p className="text-4xl" aria-hidden="true">
            🐷
          </p>
          <h2 className="mt-2 text-lg font-semibold">
            {state.imported} lançamento{state.imported === 1 ? "" : "s"} importado
            {state.imported === 1 ? "" : "s"}
          </h2>
          {state.skipped > 0 && (
            <p className="mt-1 text-sm text-zinc-500">{state.skipped} já existiam e foram ignorados.</p>
          )}
          <div className="mt-5 flex flex-col justify-center gap-2 sm:flex-row">
            <Link
              href="/transacoes"
              className="inline-flex items-center justify-center rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700"
            >
              Ver transações
            </Link>
            <SecondaryButton onClick={() => setState({ step: "upload" })}>Importar outro arquivo</SecondaryButton>
          </div>
        </Card>
      )}
    </>
  );
}
