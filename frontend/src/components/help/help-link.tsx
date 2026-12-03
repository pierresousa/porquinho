import Link from "next/link";

/** "Como funciona?" — leva para o tópico da central de ajuda, já aberto em detalhes. */
export function HelpLink({ topic, label = "Como funciona?" }: { topic: string; label?: string }) {
  return (
    <Link href={`/ajuda#${topic}`} className="inline-flex items-center gap-1 text-sm font-medium text-brand-600 hover:underline">
      <span aria-hidden="true" className="flex h-4 w-4 items-center justify-center rounded-full border border-current text-[10px] font-bold">?</span>
      {label}
    </Link>
  );
}
