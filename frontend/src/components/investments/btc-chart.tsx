"use client";

import {
  ColorType,
  CrosshairMode,
  LineSeries,
  LineStyle,
  PriceScaleMode,
  createChart,
  createSeriesMarkers,
  type IChartApi,
  type ISeriesApi,
  type Time,
} from "lightweight-charts";
import { useEffect, useRef, useState } from "react";

import type { BtcAnalysis } from "@/lib/types";

// Slots 1–4 da paleta categórica validada (ordem fixa = segura para daltonismo nas linhas vizinhas).
export const SERIES_COLORS = {
  close: "#2a78d6",
  sma50: "#eb6834",
  sma200: "#1baf7a",
  wma200: "#eda100",
} as const;
const STATUS = { good: "#0ca30c", critical: "#d03b3b", neutral: "#78716c" };

const SERIES = [
  { key: "close", label: "Preço", width: 2 },
  { key: "sma50", label: "Média 50d", width: 1 },
  { key: "sma200", label: "Média 200d", width: 1 },
  { key: "wma200", label: "Média 200 sem.", width: 2 },
] as const;
type SeriesKey = (typeof SERIES)[number]["key"];

type MarkerStyle = {
  position: "aboveBar" | "belowBar";
  shape: "circle" | "square" | "arrowUp" | "arrowDown";
  color: string;
  text: string;
};

const MARKER_STYLE: Record<BtcAnalysis["markers"][number]["kind"], MarkerStyle> = {
  buy: { position: "belowBar", shape: "arrowUp", color: STATUS.good, text: "Compra" },
  sell: { position: "aboveBar", shape: "arrowDown", color: STATUS.critical, text: "Venda" },
  pi_top: { position: "aboveBar", shape: "arrowDown", color: STATUS.critical, text: "Pi Cycle" },
  high: { position: "aboveBar", shape: "circle", color: STATUS.neutral, text: "Topo" },
  low: { position: "belowBar", shape: "circle", color: STATUS.neutral, text: "Fundo" },
  halving: { position: "belowBar", shape: "square", color: "#6250d6", text: "Halving" },
};

function money(value: number, currency: string) {
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency,
    maximumFractionDigits: value >= 1000 ? 0 : 2,
  }).format(value);
}

export function BtcChart({ data, logScale }: { data: BtcAnalysis; logScale: boolean }) {
  const container = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<{ date: string; values: Partial<Record<SeriesKey, number>> } | null>(null);

  useEffect(() => {
    if (!container.current) return;
    const chart: IChartApi = createChart(container.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "#78716c",
        fontSize: 11,
        attributionLogo: true,
      },
      grid: { vertLines: { visible: false }, horzLines: { color: "#efeeec" } },
      rightPriceScale: { borderVisible: false, mode: logScale ? PriceScaleMode.Logarithmic : PriceScaleMode.Normal },
      timeScale: { borderVisible: false },
      crosshair: { mode: CrosshairMode.Normal },
      localization: { locale: "pt-BR", priceFormatter: (p: number) => money(p, data.currency) },
    });

    const handles = new Map<SeriesKey, ISeriesApi<"Line">>();
    for (const s of SERIES) {
      const series = chart.addSeries(LineSeries, {
        color: SERIES_COLORS[s.key],
        lineWidth: s.width,
        title: s.key === "close" ? "" : s.label,
        priceLineVisible: false,
        lastValueVisible: true,
        crosshairMarkerVisible: s.key === "close",
      });
      series.setData(
        data.points
          .filter((p) => p[s.key] !== null)
          .map((p) => ({ time: p.date as Time, value: p[s.key] as number })),
      );
      handles.set(s.key, series);
    }

    const price = handles.get("close")!;
    createSeriesMarkers(
      price,
      data.markers.map((m) => {
        const style = MARKER_STYLE[m.kind];
        return { time: m.date as Time, position: style.position, shape: style.shape, color: style.color, text: style.text };
      }),
    );
    // Faixas de referência: zonas indicativas pelo Mayer Multiple (relativas à média de 200 dias atual).
    if (data.levels.buy_mayer) {
      price.createPriceLine({
        price: data.levels.buy_mayer,
        color: STATUS.good,
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: "Zona de compra (Mayer 0,8)",
      });
    }
    if (data.levels.sell_mayer) {
      price.createPriceLine({
        price: data.levels.sell_mayer,
        color: STATUS.critical,
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: "Zona de venda (Mayer 2,4)",
      });
    }

    chart.subscribeCrosshairMove((param) => {
      if (!param.time || !param.seriesData.size) {
        setHover(null);
        return;
      }
      const values: Partial<Record<SeriesKey, number>> = {};
      handles.forEach((series, key) => {
        const point = param.seriesData.get(series) as { value?: number } | undefined;
        if (point?.value !== undefined) values[key] = point.value;
      });
      setHover({ date: String(param.time), values });
    });

    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [data, logScale]);

  const last = data.points[data.points.length - 1];
  const shown = hover ?? {
    date: last?.date ?? "",
    values: { close: last?.close, sma50: last?.sma50 ?? undefined, sma200: last?.sma200 ?? undefined, wma200: last?.wma200 ?? undefined },
  };

  return (
    <div>
      <ul className="mb-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-zinc-600" aria-label="Legenda">
        <li className="font-medium text-zinc-900">
          {shown.date ? new Date(`${shown.date}T12:00:00`).toLocaleDateString("pt-BR") : ""}
        </li>
        {SERIES.map((s) => (
          <li key={s.key} className="flex items-center gap-1.5">
            <span className="h-0.5 w-4 rounded" style={{ backgroundColor: SERIES_COLORS[s.key] }} aria-hidden="true" />
            {s.label}
            {shown.values[s.key] !== undefined && (
              <span className="font-medium text-zinc-900">{money(shown.values[s.key] as number, data.currency)}</span>
            )}
          </li>
        ))}
      </ul>
      <div ref={container} className="h-80 w-full sm:h-96" role="img" aria-label="Gráfico do preço do Bitcoin com médias móveis e marcadores" />
      <p className="mt-2 text-[11px] leading-relaxed text-zinc-500">
        Marcadores: <span style={{ color: STATUS.good }}>▲ Compra</span> (Mayer &lt; 0,8 ou preço abaixo da média de 200
        semanas) · <span style={{ color: STATUS.critical }}>▼ Venda</span> (Mayer &gt; 2,4 ou Pi Cycle) · ● topos e
        fundos locais · ■ halving. Linhas tracejadas: zonas pelo Mayer Multiple de hoje.
      </p>
    </div>
  );
}
