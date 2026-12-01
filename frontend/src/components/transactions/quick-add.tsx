"use client";

import { usePathname } from "next/navigation";
import { useState } from "react";

import { Sheet } from "@/components/sheet";
import { TransactionForm } from "@/components/transactions/transaction-form";

/** Botão "+" no celular: anotar um gasto na hora (Pix, dinheiro). Ao importar o extrato,
 *  o mesmo valor em até 2 dias aparece como "possível duplicata" para não contar duas vezes. */
// Só onde anotar um gasto é a ação principal; nas outras telas o botão ficava por cima de formulários.
const SHOW_ON = ["/dashboard", "/transacoes"];

export function QuickAdd() {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  if (!SHOW_ON.includes(pathname)) return null;
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Lançamento rápido"
        data-quick-add
        className="fixed bottom-[calc(4.75rem+env(safe-area-inset-bottom))] right-4 z-30 flex h-14 w-14 items-center justify-center rounded-full bg-brand-600 text-white shadow-lg shadow-brand-600/30 hover:bg-brand-700 md:hidden"
      >
        <svg viewBox="0 0 24 24" width={26} height={26} fill="none" stroke="currentColor" strokeWidth={2.4} strokeLinecap="round" aria-hidden="true">
          <path d="M12 5v14M5 12h14" />
        </svg>
      </button>
      <Sheet open={open} title="Lançamento rápido" onClose={() => setOpen(false)}>
        {open && <TransactionForm onDone={() => setOpen(false)} />}
        <p className="mt-3 text-xs text-zinc-500">
          Quando você importar o extrato, um lançamento igual (mesma conta e valor, até 2 dias de diferença) aparece
          como possível duplicata para você não contar duas vezes.
        </p>
      </Sheet>
    </>
  );
}
