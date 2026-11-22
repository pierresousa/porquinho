"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { LogoutIcon, PiggyLogo } from "@/components/icons";
import { useAuth } from "@/lib/auth-context";

import { ContextSwitcher } from "./context-switcher";
import { NAV_ITEMS, isActive } from "./nav-items";

/** Navegação lateral — só desktop (md+). */
export function Sidebar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();

  return (
    <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col border-r border-zinc-200 bg-white md:flex">
      <div className="flex items-center gap-2.5 px-5 pb-4 pt-6">
        <PiggyLogo />
        <span className="text-lg font-semibold tracking-tight">Porquinho</span>
      </div>

      <div className="px-4 pb-4">
        <ContextSwitcher />
      </div>

      <nav className="flex-1 space-y-0.5 px-3" aria-label="Principal">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                active
                  ? "bg-brand-50 text-brand-700"
                  : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
              }`}
            >
              <Icon className="h-[18px] w-[18px]" />
              {label}
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-zinc-200 p-4">
        <p className="truncate text-sm font-medium text-zinc-900">{user?.name}</p>
        <p className="truncate text-xs text-zinc-500">{user?.email}</p>
        <button
          type="button"
          onClick={logout}
          className="mt-3 flex items-center gap-2 text-sm text-zinc-500 transition hover:text-brand-700"
        >
          <LogoutIcon className="h-4 w-4" />
          Sair
        </button>
      </div>
    </aside>
  );
}
