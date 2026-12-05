import Link from "next/link";

import { PiggyLogo } from "@/components/icons";

export function SiteFooter() {
  return (
    <footer className="border-t border-plum/10 bg-paper">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-10 text-sm text-plum/70 sm:flex-row sm:items-center sm:px-8">
        <div className="flex items-center gap-2">
          <PiggyLogo className="h-7 w-7" />
          <span className="font-display font-bold text-plum">Porquinho Finance</span>
        </div>
        <nav className="flex flex-wrap gap-x-6 gap-y-2 sm:ml-auto" aria-label="Rodapé">
          <Link href="/ajuda" className="hover:text-plum">Ajuda</Link>
          <Link href="/termos" className="hover:text-plum">Termos de uso</Link>
          <Link href="/privacidade" className="hover:text-plum">Privacidade</Link>
          <a href="https://github.com/pierresousa/porquinho" target="_blank" rel="noreferrer" className="hover:text-plum">
            Código aberto
          </a>
          <Link href="/login" className="hover:text-plum">Entrar</Link>
        </nav>
        <p className="text-xs text-plum/55">© 2026 Porquinho Finance. Grátis, sem fins lucrativos e feito no Brasil.</p>
      </div>
    </footer>
  );
}
