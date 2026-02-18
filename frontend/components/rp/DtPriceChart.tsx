"use client";

import React from "react";
import { fetchDtHistoryByVmpp } from "@/lib/api/rp";
import type { DtHistoryResponse } from "@/lib/types/rp";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

const gbpFmt = new Intl.NumberFormat("en-GB", {
  style: "currency",
  currency: "GBP",
});

export default function DtPriceChart({
  vppid,
  months = 12,
}: {
  vppid: string | null;
  months?: number;
}) {
  const [data, setData] = React.useState<DtHistoryResponse | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!vppid) {
      setData(null);
      setError(null);
      return;
    }

    let cancelled = false;

    setLoading(true);
    setError(null);

    fetchDtHistoryByVmpp(vppid, months)
        .then((r) => {
            if (cancelled) return;

            if (r.ok === false) {
            throw new Error(r.message || `HTTP ${r.status}`);
            }

            setData(r.data);
        })
      .catch((e) => {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : "Failed to load DT history");
      })
      .finally(() => {
        if (cancelled) return;
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [vppid, months]);

  if (!vppid) {
    return (
      <div className="rounded-xl border p-4 text-sm text-muted-foreground">
        Select a listing to see DT price history.
      </div>
    );
  }

  if (loading) {
    return (
      <div className="rounded-xl border p-4 text-sm text-muted-foreground">
        Loading DT price history…
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border p-4 text-sm">
        <div className="font-medium">DT history failed to load</div>
        <div className="text-muted-foreground">{error}</div>
      </div>
    );
  }

  const points = data?.points ?? [];
  if (points.length === 0) {
    return (
      <div className="rounded-xl border p-4 text-sm text-muted-foreground">
        No DT history stored yet for this item.
      </div>
    );
  }

  const chartData = points.map((p) => ({
    month: p.month.slice(0, 7), // YYYY-MM
    price_gbp: p.price_pence / 100,
  }));

  return (
    <div className="rounded-xl border p-4">
      <div className="mb-3 flex items-center justify-between">
        <div className="font-medium">Drug Tariff Pt VIII price history</div>
        <div className="text-xs text-muted-foreground">Last {months} months</div>
      </div>

      <div className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="month" />
            <YAxis tickFormatter={(v) => gbpFmt.format(Number(v))} />
            <Tooltip
              formatter={(v: any) => gbpFmt.format(Number(v))}
              labelFormatter={(l) => `Month: ${l}`}
            />
            <Line type="monotone" dataKey="price_gbp" dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

