"use client";

import { useEffect, useMemo, useState } from "react";
import type { EpdContext } from "@/lib/types/epd-context";
import Link from "next/link";

type TrendRow = {
  snapshot_month: string;
  actual_cost: string;
  items: string;
  total_quantity: string;
};

type TrendResponse = {
  local: TrendRow[];
  national: TrendRow[];
};

type LoadState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "success"; data: TrendRow[] };

function formatMonthLabel(value: string): string {
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value.slice(0, 7);

  return d.toLocaleDateString("en-GB", {
    month: "short",
    year: "2-digit",
  });
}

export default function EpdProductTrendCard({
  context,
  postcode,
}: {
  context: EpdContext;
  postcode: string;
}) {
  const [state, setState] = useState<LoadState>({ status: "idle" });

  useEffect(() => {
    if (!context.bnfPrefix) {
      setState({ status: "idle" });
      return;
    }

    let cancelled = false;

    async function loadTrend() {
      setState({ status: "loading" });

      try {
        const url =
          `/api/epd/product-trend?postcode=${encodeURIComponent(postcode)}` +
          `&bnf_code_prefix=${encodeURIComponent(context.bnfPrefix ?? "")}`;

        const res = await fetch(url, {
          method: "GET",
          cache: "no-store",
        });

        if (!res.ok) {
          throw new Error(`Failed to load trend (${res.status})`);
        }

        const data = (await res.json()) as TrendResponse;

        if (!cancelled) {
          setState({
            status: "success",
            data: Array.isArray(data.local) ? data.local : [],
          });
        }
      } catch (error) {
        if (!cancelled) {
          setState({
            status: "error",
            message:
              error instanceof Error ? error.message : "Failed to load trend.",
          });
        }
      }
    }

    loadTrend();

    return () => {
      cancelled = true;
    };
  }, [context.bnfPrefix, postcode]);

  const miniTrend = useMemo(() => {
    if (state.status !== "success") return [];

    const lastThree = state.data.slice(-3);
    const values = lastThree.map((r) => Number(r.actual_cost));
    const maxValue = Math.max(...values, 1);

    return lastThree.map((r) => {
      const value = Number(r.actual_cost);
      const heightPct = Math.max(18, Math.round((value / maxValue) * 100));

      return {
        label: formatMonthLabel(r.snapshot_month),
        value,
        heightPct,
      };
    });
  }, [state]);

  const rangeLabel = useMemo(() => {
    if (state.status !== "success" || state.data.length === 0) return "No trend data";

    const first = state.data[0]?.snapshot_month;
    const last = state.data[state.data.length - 1]?.snapshot_month;

    if (!first || !last) return "No trend data";

    return `${formatMonthLabel(first)} to ${formatMonthLabel(last)}`;
  }, [state]);

  const trendHref = context.bnfPrefix
    ? `/rp/epd/trend?bnf_code_prefix=${encodeURIComponent(
        context.bnfPrefix
      )}&postcode=${encodeURIComponent(postcode)}${
        context.name ? `&drug_name=${encodeURIComponent(context.name)}` : ""
      }`
    : "";

  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      <div className="flex items-center justify-between gap-3">
        <div className="font-semibold text-gray-800">Trend</div>

        {context.bnfPrefix ? (
          <Link
            href={trendHref}
            className="rounded-xl border px-3 py-1 text-xs text-gray-600 hover:bg-gray-50"
          >
            View full trend
          </Link>
        ) : (
          <span className="text-xs text-gray-400">No link available</span>
        )}
      </div>

      <div className="mt-2 inline-block rounded-full bg-gray-100 px-2 py-1 text-[10px] text-gray-600">
        {rangeLabel}
      </div>

      {context.name && (
        <div className="mt-2 rounded-xl border bg-gray-50 px-3 py-2 text-sm font-medium text-gray-800">
          {context.name}
        </div>
      )}

      {/* <div className="mt-2 text-[10px] text-gray-400 break-all">{trendHref}</div> */}

      {state.status === "loading" && (
        <div className="mt-3 text-sm text-gray-500">Loading trend…</div>
      )}

      {state.status === "error" && (
        <div className="mt-3 text-sm text-red-600">{state.message}</div>
      )}

      {state.status === "success" && miniTrend.length > 0 && (
        <div className="mt-3 rounded-xl border border-dashed bg-gray-50 p-4">
          <div className="flex h-20 items-end gap-3">
            {miniTrend.map((point) => (
              <div
                key={point.label}
                className="flex h-full flex-1 flex-col items-center justify-end gap-2"
              >
                <div
                  className="w-full rounded-t bg-sky-400/80"
                  style={{ height: `${point.heightPct}%` }}
                  title={`£${point.value.toLocaleString("en-GB", {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2,
                  })}`}
                />
                <div className="text-[10px] text-gray-600">{point.label}</div>
              </div>
            ))}
          </div>

          <p className="mt-2 text-[11px] text-gray-500">
            Mini preview based on local actual cost. Open full view for detailed analysis.
          </p>
        </div>
      )}
    </div>
  );
}