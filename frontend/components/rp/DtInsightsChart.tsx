"use client";

import React from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
  ComposedChart,
} from "recharts";
import type { DtSeriesPoint } from "@/lib/types/rp";

const gbpFmt = new Intl.NumberFormat("en-GB", {
  style: "currency",
  currency: "GBP",
});

function toGbp(pence: number | null | undefined): number | null {
  if (pence === null || pence === undefined) return null;
  return pence / 100;
}

function monthLabel(iso: string): string {
  // "2026-02-01" -> "2026-02"
  return iso?.slice(0, 7) ?? "";
}

function InsightDot(props: any) {
  const { cx, cy, payload } = props;
  if (cx == null || cy == null) return null;

  const isConc = !!payload?.is_concession;
  const isHigh = !!payload?.is_high_uplift;

  // If concessions highlighting is off and not high uplift, hide dot
  if (!payload?.__highlightConcessions && !isHigh) return null;

  // If concessions highlighting is on, show dot for conc OR high uplift
  if (payload?.__highlightConcessions) {
    if (!isConc && !isHigh) return null;
  }

  const r = isHigh ? 5 : 3;
  return <circle cx={cx} cy={cy} r={r} />;
}

  export default function DtInsightsChart({
    points,
    showBase,
    showUplift,
    highlightConcessions,
    
  }: {
    points: DtSeriesPoint[];
    showBase: boolean;
    showUplift: boolean;
    highlightConcessions: boolean;
    
  }) {
    const chartData = points.map((p) => {
      const base = p.dt_price_pence ?? null;
      const uplift = (p.uplift_pence ?? 0) as number;
    
      const upliftPct =
        base && base > 0
          ? (uplift / base) * 100
          : 0;
    
      return {
        month: monthLabel(p.month),
        base_gbp: toGbp(p.dt_price_pence),
        effective_gbp: toGbp(p.effective_price_pence),
        uplift_gbp: toGbp(p.uplift_pence ?? 0),
        is_concession: p.is_concession,
    
      
    
        __highlightConcessions: highlightConcessions,
      };
    });

  return (
    <div className="h-60">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="month" />
          <YAxis
            yAxisId="left"
            tickFormatter={(v) => gbpFmt.format(Number(v))}
          />
          {showUplift && (
            <YAxis
              yAxisId="right"
              orientation="right"
              tickFormatter={(v) => gbpFmt.format(Number(v))}
            />
          )}

          <Tooltip
            formatter={(v: any, name: any, ctx: any) => {
              const label =
                name === "effective_gbp"
                  ? "Effective DT"
                  : name === "base_gbp"
                    ? "Base DT"
                    : name === "uplift_gbp"
                      ? "Uplift"
                      : name;
              return [gbpFmt.format(Number(v)), label];
            }}
            labelFormatter={(l) => `Month: ${l}`}
          />

          {showUplift && (
            <Bar
              yAxisId="right"
              dataKey="uplift_gbp"
              barSize={10}
              opacity={0.35}
            />
          )}

          {/* Effective DT line (default) */}
          <Line
            yAxisId="left"
            type="monotone"
            dataKey="effective_gbp"
            dot={<InsightDot />}
            activeDot={{ r: 4 }}
          />

          {/* Base DT line (optional) */}
          {showBase && (
            <Line
              yAxisId="left"
              type="monotone"
              dataKey="base_gbp"
              dot={false}
              strokeDasharray="4 4"
              opacity={0.7}
            />
          )}
        </ComposedChart>
      </ResponsiveContainer>
      
    </div>
    
  );
}


