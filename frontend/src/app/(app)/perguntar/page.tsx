"use client";

import { useState, type FormEvent } from "react";

import { Button, Card, PageHeader } from "@/components/ui";
import { formatBRL } from "@/lib/format";
import { useAsk, useAskExamples, useAskFeedback } from "@/lib/queries";
import type { AskAnswer } from "@/lib/types";
import { HelpLink } from "@/components/help/help-link";

/**
 * Ajudar o Perguntar a aprender: a pessoa escolhe enviar a pergunta (e, se quiser, o que esperava).
 * Vai sem números e sem o nome dela; é o que quem mantém o Porquinho usa para ensinar novos jeitos de perguntar.
 */
function Feedback({ question, data }: { question: string; data: AskAnswer }) {
  const send = useAskFeedback();
  const [open, setOpen] = useState(false);
  const [comment, setComment] = useState("");
  const kind = data.understood ? "wrong_answer" : "not_understood";

  if (send.isSuccess) {
    return <p className="mt-4 text-xs text-zinc-500" role="status">Obrigado! Isso ajuda o Porquinho a entender melhor.</p>;
  }
  function submit() {
    send.mutate({ kind, question, interpretation: data.interpretation, comment: comment.trim() || null });
  }
  return (
    <div className="mt-4 border-t border-zinc-100 pt-3 text-xs text-zinc-500">
      {!open ? (
        <button type="button" className="font-medium text-brand-600" onClick={() => (data.understood ? setOpen(true) : submit())}
          disabled={send.isPending}>
          {data.understood ? "Resposta errada?" : "Enviar esta pergunta para o Porquinho aprender"}
        </button>
      ) : (
        <div className="space-y-2">
          <label htmlFor="ask-feedback" className="block text-zinc-600">O que você esperava? (opcional)</label>
          <textarea id="ask-feedback" rows={2} maxLength={300} value={comment} onChange={(e) => setComment(e.target.value)}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm text-zinc-900" />
          <div className="flex gap-2">
            <Button type="button" onClick={submit} loading={send.isPending}>Enviar</Button>
            <button type="button" className="text-zinc-500" onClick={() => setOpen(false)}>Cancelar</button>
          </div>
        </div>
      )}
      <p className="mt-1">Vai só o texto da pergunta, sem números (valores e datas viram #) e sem o seu nome.</p>
      {send.isError && <p className="mt-1 text-rose-700">Não foi possível enviar agora.</p>}
    </div>
  );
}

export default function AskPage() {
  const examples = useAskExamples();
  const [text, setText] = useState("");
  const [asked, setAsked] = useState<string | null>(null);
  const answer = useAsk(asked);

  function submit(question: string) {
    const q = question.trim();
    if (!q) return;
    setText(q);
    setAsked(q);
  }

  return (
    <>
      <PageHeader
        title="Perguntar"
        subtitle="Pergunte sobre seus gastos e ganhos em português. A resposta é calculada aqui mesmo, com os seus lançamentos: nada é enviado para fora."
      />
      <div className="-mt-2 mb-4"><HelpLink topic="perguntar" /></div>
      <Card>
        <form
          className="flex flex-col gap-2 sm:flex-row"
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            submit(text);
          }}
        >
          <label htmlFor="ask-input" className="sr-only">Sua pergunta</label>
          <input
            id="ask-input"
            value={text}
            maxLength={300}
            onChange={(e) => setText(e.target.value)}
            placeholder="Ex.: quanto gastei com iFood em 2026?"
            className="min-w-0 flex-1 rounded-xl border border-zinc-200 px-3.5 py-2.5 text-base focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
          />
          <Button type="submit" loading={answer.isFetching}>Perguntar</Button>
        </form>
        <div className="mt-3 flex flex-wrap gap-2">
          {(examples.data ?? []).map((ex) => (
            <button key={ex} type="button" onClick={() => submit(ex)}
              className="rounded-full bg-zinc-100 px-3 py-1.5 text-xs text-zinc-700 hover:bg-zinc-200">
              {ex}
            </button>
          ))}
        </div>
      </Card>

      {asked && (
        <div className="mt-4" aria-live="polite">
        <Card>
          {answer.isPending ? (
            <div className="h-16 animate-pulse rounded-xl bg-zinc-100" />
          ) : answer.isError ? (
            <p className="text-sm text-rose-700">Não foi possível responder agora. Tente de novo.</p>
          ) : answer.data ? (
            <>
              <p className="text-xs text-zinc-500">{asked}</p>
              <p className="mt-1 text-lg font-medium leading-snug text-zinc-900">{answer.data.answer}</p>
              {answer.data.interpretation.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Como entendi a pergunta">
                  {answer.data.interpretation.map((c) => (
                    <li key={c} className="rounded-full bg-brand-50 px-2.5 py-1 text-xs text-brand-700">{c}</li>
                  ))}
                </ul>
              )}
              {answer.data.details.length > 0 && (
                <ul className="mt-4 divide-y divide-zinc-100">
                  {answer.data.details.map((d, i) => (
                    <li key={`${d.label}-${i}`} className="flex items-baseline justify-between gap-3 py-2 text-sm">
                      <span className="min-w-0 truncate">{d.label}{d.hint && <span className="text-xs text-zinc-500"> · {d.hint}</span>}</span>
                      <span className="shrink-0 font-semibold tabular-nums">{formatBRL(d.value)}</span>
                    </li>
                  ))}
                </ul>
              )}
              <Feedback key={asked} question={asked} data={answer.data} />
              {answer.data.suggestions.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {answer.data.suggestions.map((s) => (
                    <button key={s} type="button" onClick={() => submit(s)}
                      className="rounded-full bg-zinc-100 px-3 py-1.5 text-xs text-zinc-700 hover:bg-zinc-200">
                      {s}
                    </button>
                  ))}
                </div>
              )}
            </>
          ) : null}
        </Card>
        </div>
      )}
      <p className="mt-4 text-xs text-zinc-500">
        Entende: total gasto ou recebido, quantas vezes, média por mês, mês com mais ou menos gastos, maior compra,
        onde mais gastou e quanto sobrou — por categoria (“mercado”), assunto (“carro”, “gasolina”, “pedágio”), empresa (“iFood” ou “ifd”, “99”,
        “Uber”, “Mercado Livre”, com erros de digitação), qualquer trecho da descrição ou etiqueta (“#Viagem Praia”),
        em qualquer período (“em 2026”, “mês passado”, “1º trimestre”, “desde março”, “de 01/03 a 15/03”).
      </p>
    </>
  );
}
