"use client";

import React from "react";
import DtInsightsChart from "@/components/rp/DtInsightsChart";
import { downloadCsvFromObjects } from "@/lib/csv";
import type { DtSeriesResponse } from "@/lib/types/rp";


const gbpFmt = new Intl.NumberFormat("en-GB", {
  style: "currency",
  currency: "GBP",
});

function gbpFromPence(pence: number | null | undefined): string {
  if (pence === null || pence === undefined) return "—";
  return gbpFmt.format(pence / 100);
}

export default function DtInsightsPanel({
  vppid,
  months = 24,
}: {
  vppid: string | null;
  months?: number;
}) {
  const [data, setData] = React.useState<DtSeriesResponse | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const [showBase, setShowBase] = React.useState(false);
  const [showUplift, setShowUplift] = React.useState(false);
  const [highlightConcessions, setHighlightConcessions] = React.useState(true);
  const [windowMonths, setWindowMonths] = React.useState<12 | 24>(24);
  

  React.useEffect(() => {
    if (!vppid) {
      setData(null);
      setError(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    fetch(`/api/rp/vmpp/${vppid}/dt-series?months=${windowMonths}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((json: DtSeriesResponse) => {
        if (cancelled) return;
        setData(json);
      })
      .catch((e) => {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : "Failed to load DT insights");
      })
      .finally(() => {
        if (cancelled) return;
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [vppid, windowMonths]);

  if (!vppid) {
    return (
      <div className="rounded-2xl border p-4 text-sm text-muted-foreground shadow-sm">
        Select a listing to see Drug Tariff Insights.
      </div>
    );
  }

  if (loading) {
    return (
      <div className="rounded-2xl border p-4 text-sm text-muted-foreground shadow-sm">
        Loading Drug Tariff Insights…
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border p-4 text-sm shadow-sm">
        <div className="font-medium">DT insights failed to load</div>
        <div className="text-muted-foreground">{error}</div>
      </div>
    );
  }

  const points = data?.points ?? [];
  if (!data || points.length === 0) {
    return (
      <div className="rounded-2xl border p-4 text-sm text-muted-foreground shadow-sm">
        No DT monthly data stored yet for this item.
      </div>
    );
  }

  const effectiveSeries = points
  .map(p => p.effective_price_pence)
  .filter((v): v is number => typeof v === "number");

  const firstEff = effectiveSeries.length ? effectiveSeries[0] : null;
  const lastEff = effectiveSeries.length ? effectiveSeries[effectiveSeries.length - 1] : null;

  const pctChange = firstEff && firstEff > 0 && lastEff != null ? ((lastEff - firstEff) / firstEff) * 100 : null;

  const onDownload = () => {
    if (!data) return;
  
    const rows = points.map((p) => ({
      month: p.month.slice(0, 7),
      dt_price_gbp: gbpFromPence(p.dt_price_pence),
      concession_price_gbp: gbpFromPence(p.concession_price_pence),
      effective_price_gbp: gbpFromPence(p.effective_price_pence),
      uplift_gbp: gbpFromPence(p.uplift_pence ?? 0),
      is_concession: p.is_concession ? "yes" : "no",
    }));
  
    downloadCsvFromObjects(
      `dt-insights-${data.vppid}-${data.month_end}.csv`,
      rows
    );
  };

  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="font-medium">Drug Tariff Insights</div>
          <div className="text-xs text-muted-foreground">
            Last {months} months • Ending {data.month_end}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
  {/* Window toggle */}
  <div className="flex items-center overflow-hidden rounded-xl border">
            {[12, 24].map((m) => (
            <button
                key={m}
                type="button"
                onClick={() => setWindowMonths(m as 12 | 24)}
        className={[
          "px-3 py-2 text-sm",
          windowMonths === m ? "bg-gray-100 font-medium" : "hover:bg-gray-50",
        ].join(" ")}
        aria-pressed={windowMonths === m}
      >
        {m}m
      </button>
    ))}
  </div>

        <button
            type="button"
            className="rounded-xl border px-3 py-2 text-sm hover:bg-gray-50"
            onClick={() => setShowBase((v) => !v)}
        >
            {showBase ? "Hide base DT" : "Show base DT"}
        </button>

        <button
            type="button"
            className="rounded-xl border px-3 py-2 text-sm hover:bg-gray-50"
            onClick={() => setShowUplift((v) => !v)}
        >
            {showUplift ? "Hide uplift" : "Show uplift"}
        </button>

        <button
            type="button"
            className="rounded-xl border px-3 py-2 text-sm hover:bg-gray-50"
            onClick={() => setHighlightConcessions((v) => !v)}
        >
            {highlightConcessions ? "Concessions: on" : "Concessions: off"}
        </button>

        <button
            type="button"
            className="rounded-xl border px-3 py-2 text-sm hover:bg-gray-50"
            onClick={onDownload}
        >
            Download CSV
        </button>
        </div>
        
      </div>

      <DtInsightsChart
        points={points}
        showBase={showBase}
        showUplift={showUplift}
        highlightConcessions={highlightConcessions}
        
      />
      

      {/* Stats cards */}
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard
          title="Volatility score"
          value={data.stats.volatility_score.toFixed(2)}
          subtitle="Share of months on concession (0–1)"
        />
        <StatCard
          title="% concession months"
          value={`${data.stats.pct_months_concession.toFixed(1)}%`}
          subtitle={`${data.stats.concession_months}/${data.stats.months_with_data} months`}
        />
        <StatCard
          title="Avg reimbursement"
          value={gbpFromPence(data.stats.avg_effective_price_pence)}
          subtitle="Average effective DT"
        />
        <StatCard
          title="Peak uplift"
          value={gbpFromPence(data.stats.peak_uplift_pence)}
          subtitle={`Last conc: ${data.stats.last_concession_month?.slice(0, 7) ?? "—"}`}
        />
        <StatCard
          title="% change (first → last)"
          value={pctChange === null ? "—" : `${pctChange.toFixed(1)}%`}
          subtitle={pctChange === null ? "" : `${gbpFromPence(firstEff)} → ${gbpFromPence(lastEff)}`}
        />
      </div>
    </div>
  );
}

function StatCard({ title, value, subtitle }: { title: string; value: string; subtitle?: string }) {
  return (
    <div className="rounded-2xl border p-3 shadow-sm">
      <div className="text-xs text-muted-foreground">{title}</div>
      <div className="mt-1 text-lg font-semibold">{value}</div>
      {subtitle && <div className="mt-1 text-xs text-muted-foreground">{subtitle}</div>}
    </div>
  );
}

