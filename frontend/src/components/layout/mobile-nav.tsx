"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { PiggyLogo, SlidersIcon } from "@/components/icons";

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
  const items = NAV_ITEMS.filter((item) => item.mobile);

  return (
    <nav
      aria-label="Principal"
      className="fixed inset-x-0 bottom-0 z-20 border-t border-zinc-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden"
    >
      <ul className="grid grid-cols-5">
        {items.map(({ href, shortLabel, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={`flex flex-col items-center gap-1 py-2.5 text-[11px] font-medium transition ${
                  active ? "text-brand-600" : "text-zinc-500"
                }`}
              >
                <Icon className="h-[22px] w-[22px]" strokeWidth={active ? 2.2 : 1.8} />
                {shortLabel}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
