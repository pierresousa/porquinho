"use client";

import { useEffect, useMemo, useState } from "react";

import { HELP, type HelpBlock, type HelpTopic } from "@/content/help";

function normalize(text: string) {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

function topicText(t: HelpTopic) {
  const blocks = t.details.map((b) => ("p" in b ? b.p : "tip" in b ? b.tip : b.list.join(" ")));
  return normalize([t.title, t.where ?? "", ...t.quick, ...blocks].join(" "));
}

function Block({ block }: { block: HelpBlock }) {
  if ("p" in block) return <p>{block.p}</p>;
  if ("tip" in block) {
    return <p className="rounded-xl bg-brand-50 px-3.5 py-2.5 text-plum/85 ring-1 ring-brand-200"><strong>Dica:</strong> {block.tip}</p>;
  }
  return (
    <ul className="list-disc space-y-1.5 pl-5">
      {block.list.map((item) => <li key={item}>{item}</li>)}
    </ul>
  );
}

function Topic({ topic, open }: { topic: HelpTopic; open: boolean }) {
  return (
    <article id={topic.id} className="scroll-mt-6 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-plum/10">
      <h3 className="font-display text-xl font-bold tracking-tight">{topic.title}</h3>
      {topic.where && <p className="mt-0.5 text-sm text-plum/55">Onde: {topic.where}</p>}
      <h4 className="mt-4 text-sm font-semibold text-brand-700">Em 1 minuto</h4>
      <ul className="mt-1.5 space-y-1.5 text-[0.95rem] leading-relaxed text-plum/85">
        {topic.quick.map((q) => (
          <li key={q} className="flex gap-2">
            <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-500" />
            <span>{q}</span>
          </li>
        ))}
      </ul>
      <details className="group mt-4" open={open}>
        <summary className="cursor-pointer select-none text-sm font-semibold text-brand-700 hover:text-brand-800">
          <span className="group-open:hidden">Ver em detalhes</span>
          <span className="hidden group-open:inline">Em detalhes</span>
        </summary>
        <div className="mt-3 space-y-3 text-[0.95rem] leading-relaxed text-plum/80">
          {topic.details.map((b, i) => <Block key={i} block={b} />)}
        </div>
      </details>
    </article>
  );
}

/** Lista de tópicos com busca. Quem chega por /ajuda#caixinhas já vê os detalhes abertos. */
export function HelpBrowser() {
  const [query, setQuery] = useState("");
  const [hash, setHash] = useState("");

  useEffect(() => {
    const read = () => setHash(window.location.hash.slice(1));
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  const groups = useMemo(() => {
    const words = normalize(query).split(/\s+/).filter(Boolean);
    if (!words.length) return HELP;
    return HELP.map((g) => ({
      ...g,
      topics: g.topics.filter((t) => {
        const text = topicText(t);
        return words.every((w) => text.includes(w));
      }),
    })).filter((g) => g.topics.length);
  }, [query]);

  return (
    <>
      <div className="mt-8">
        <label htmlFor="help-search" className="sr-only">Buscar na ajuda</label>
        <input
          id="help-search"
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Buscar: caixinha, fatura, importar, DARF…"
          className="w-full rounded-2xl border border-plum/15 bg-white px-4 py-3 text-base shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
        />
      </div>

      {!query && (
        <nav aria-label="Tópicos" className="mt-6 grid gap-x-8 gap-y-4 sm:grid-cols-2">
          {HELP.map((g) => (
            <div key={g.title}>
              <p className="text-sm font-semibold text-plum">{g.title}</p>
              <ul className="mt-1 space-y-0.5 text-sm">
                {g.topics.map((t) => (
                  <li key={t.id}>
                    <a href={`#${t.id}`} className="text-brand-700 hover:underline">{t.title}</a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>
      )}

      {groups.length === 0 ? (
        <p className="mt-10 text-plum/70">Nada encontrado para “{query}”. Tente outra palavra.</p>
      ) : (
        groups.map((g) => (
          <section key={g.title} className="mt-12" aria-labelledby={`g-${g.title}`}>
            <h2 id={`g-${g.title}`} className="font-display text-2xl font-extrabold tracking-tight">{g.title}</h2>
            <div className="mt-4 space-y-4">
              {g.topics.map((t) => <Topic key={t.id} topic={t} open={hash === t.id || Boolean(query)} />)}
            </div>
          </section>
        ))
      )}
    </>
  );
}
