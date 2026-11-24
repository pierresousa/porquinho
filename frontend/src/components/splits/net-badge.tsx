import { formatBRL } from "@/lib/format";

/** Saldo de uma parte: positivo = tem a receber; negativo = deve. */
export function NetBadge({ net, className = "" }: { net: string; className?: string }) {
  const value = Number(net);
  if (Math.abs(value) < 0.005) {
    return <span className={`shrink-0 text-sm text-zinc-500 ${className}`}>quite</span>;
  }
  const receives = value > 0;
  return (
    <span className={`shrink-0 text-right text-sm ${className}`}>
      <span className="block text-xs text-zinc-500">{receives ? "a receber" : "deve"}</span>
      <span className={`font-semibold tabular-nums ${receives ? "text-emerald-700" : "text-red-700"}`}>
        {formatBRL(Math.abs(value))}
      </span>
    </span>
  );
}
