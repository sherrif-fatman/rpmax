"use client";

import { useEffect, useState } from "react";
import type { EpdContext } from "@/lib/types/epd-context";

type EpdSummaryResponse = {
  month: string;
  postcode: string | null;
  icb_code: string | null;
  snomed_code: string | null;
  bnf_presentation_code: string | null;
  bnf_code_prefix: string | null;
  match_type: string;
  match_scope: string;
  summary: {
    matched_fact_rows: number;
    total_items: string;
    total_quantity: string;
    total_total_quantity: string;
    total_nic: string;
    total_actual_cost: string;
    total_source_row_count: number;
    distinct_presentations: number;
    distinct_snomed_codes: number;
    distinct_bnf_prefixes: number;
    distinct_postcodes: number;
    distinct_icb_codes: number;
  };
};

type LoadState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "success"; data: EpdSummaryResponse["summary"] };

function SummaryCard({
  label,
  value,
}: {
  label: string;
  value: string | number;
}) {
  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      <div className="text-[11px] uppercase tracking-wide text-gray-500">
        {label}
      </div>
      <div className="mt-2 text-lg font-semibold text-gray-900">{value}</div>
    </div>
  );
}

export default function EpdSummaryCardsRail({
  context,
  month = "2026-01",
  postcode = "B43",
}: {
  context: EpdContext;
  month?: string;
  postcode?: string;
}) {
  const [state, setState] = useState<LoadState>({ status: "idle" });

  useEffect(() => {
    // ---------------------------------------------------------------
    // We currently drive the summary rail from the pharmacist-friendly
    // BNF family prefix. If we do not yet have a linked BNF prefix,
    // we stay idle and render placeholder guidance.
    // ---------------------------------------------------------------
    if (!context.bnfPrefix) {
      setState({ status: "idle" });
      return;
    }

    let isCancelled = false;

    async function loadSummary() {
      setState({ status: "loading" });

      try {
        const url =
          `/api/epd/summary?month=${encodeURIComponent(month)}` +
          `&postcode=${encodeURIComponent(postcode)}` +
          `&bnf_code_prefix=${encodeURIComponent(context.bnfPrefix ?? "")}`;

        const res = await fetch(url, {
          method: "GET",
          cache: "no-store",
        });

        if (!res.ok) {
          throw new Error(`Failed to load EPD summary (${res.status})`);
        }

        const data = (await res.json()) as EpdSummaryResponse;

        if (!isCancelled) {
          setState({ status: "success", data: data.summary });
        }
      } catch (error) {
        if (!isCancelled) {
          setState({
            status: "error",
            message:
              error instanceof Error
                ? error.message
                : "Failed to load EPD summary.",
          });
        }
      }
    }

    loadSummary();

    return () => {
      isCancelled = true;
    };
  }, [context.bnfPrefix, month, postcode]);

  // ---------------------------------------------------------------
  // IDLE
  // ---------------------------------------------------------------
  if (state.status === "idle") {
    return (
      <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
        Market summary will appear here once a linked NHS product family is found.
      </div>
    );
  }

  // ---------------------------------------------------------------
  // LOADING
  // ---------------------------------------------------------------
  if (state.status === "loading") {
    return (
      <div className="grid grid-cols-2 gap-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div
            key={i}
            className="rounded-2xl border p-4 shadow-sm animate-pulse"
          >
            <div className="h-3 w-20 rounded bg-gray-200" />
            <div className="mt-3 h-6 w-24 rounded bg-gray-200" />
          </div>
        ))}
      </div>
    );
  }

  // ---------------------------------------------------------------
  // ERROR
  // ---------------------------------------------------------------
  if (state.status === "error") {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 shadow-sm">
        Failed to load market summary: {state.message}
      </div>
    );
  }

  const summary = state.data;

  return (
    <div className="grid grid-cols-2 gap-3">
      <SummaryCard label="Total NHS spend" value={`£${summary.total_actual_cost}`} />
      <SummaryCard label="Items" value={summary.total_items} />
      <SummaryCard label="Distinct products" value={summary.distinct_presentations} />
      <SummaryCard label="BNF families" value={summary.distinct_bnf_prefixes} />
    </div>
  );
}