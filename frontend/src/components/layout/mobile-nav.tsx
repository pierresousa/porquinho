"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { GridIcon, PiggyLogo, SlidersIcon } from "@/components/icons";
import { Sheet } from "@/components/sheet";

import { ContextSwitcher } from "./context-switcher";
import { NAV_ITEMS, isActive } from "./nav-items";

/** Barra superior — só celular. */
export function MobileTopBar() {
  return (
    <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-zinc-200 bg-white/90 px-4 py-3 backdrop-blur md:hidden">
      <PiggyLogo className="h-7 w-7 shrink-0" />
      <ContextSwitcher className="min-w-0 flex-1" />
      <Link
        href="/configuracoes"
        aria-label="Configurações"
        className="rounded-lg p-2 text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900"
      >
        <SlidersIcon />
      </Link>
    </header>
  );
}

/** Navegação inferior — só celular. Respeita a área segura do iPhone. */
export function BottomNav() {
  const pathname = usePathname();
  const [moreOpen, setMoreOpen] = useState(false);
  const items = NAV_ITEMS.filter((item) => item.mobile);
  const more = NAV_ITEMS.filter((item) => !item.mobile);
  const moreActive = more.some((item) => isActive(pathname, item.href));
  const tab = (active: boolean) =>
    `flex w-full flex-col items-center gap-1 py-2.5 text-[11px] font-medium transition ${
      active ? "text-brand-600" : "text-zinc-500"
    }`;

  return (
    <>
      <nav
        aria-label="Principal"
        className="fixed inset-x-0 bottom-0 z-20 border-t border-zinc-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden"
      >
        <ul className="grid grid-cols-5">
          {items.map(({ href, shortLabel, icon: Icon }) => {
            const active = isActive(pathname, href);
            return (
              <li key={href}>
                <Link href={href} aria-current={active ? "page" : undefined} className={tab(active)}>
                  <Icon className="h-[22px] w-[22px]" strokeWidth={active ? 2.2 : 1.8} />
                  {shortLabel}
                </Link>
              </li>
            );
          })}
          <li>
            <button
              type="button"
              onClick={() => setMoreOpen(true)}
              aria-haspopup="dialog"
              aria-expanded={moreOpen}
              className={tab(moreActive)}
            >
              <GridIcon className="h-[22px] w-[22px]" strokeWidth={moreActive ? 2.2 : 1.8} />
              {moreActive ? more.find((item) => isActive(pathname, item.href))?.shortLabel : "Mais"}
            </button>
          </li>
        </ul>
      </nav>

      <Sheet open={moreOpen} title="Mais" onClose={() => setMoreOpen(false)}>
        <ul className="-mx-1 space-y-1">
          {more.map(({ href, label, hint, icon: Icon }) => {
            const active = isActive(pathname, href);
            return (
              <li key={href}>
                <Link
                  href={href}
                  onClick={() => setMoreOpen(false)}
                  aria-current={active ? "page" : undefined}
                  className={`flex items-center gap-3 rounded-xl px-3 py-3 transition ${
                    active ? "bg-brand-50 text-brand-700" : "text-zinc-800 hover:bg-zinc-50"
                  }`}
                >
                  <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${active ? "bg-brand-100" : "bg-zinc-100"}`}>
                    <Icon className="h-5 w-5" />
                  </span>
                  <span className="min-w-0">
                    <span className="block font-medium">{label}</span>
                    {hint && <span className="block truncate text-xs text-zinc-500">{hint}</span>}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </Sheet>
    </>
  );
}
