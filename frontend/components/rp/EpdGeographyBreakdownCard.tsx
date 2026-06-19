"use client";

import { useEffect, useState } from "react";
import type { EpdContext } from "@/lib/types/epd-context";

type GeographyBreakdownRow = {
  postcode?: string;
  icb_code?: string;
  items: string;
  quantity: string;
  total_quantity: string;
  nic: string;
  actual_cost: string;
  source_row_count: number;
  distinct_presentations: number;
  distinct_snomed_codes: number;
  bnf_code_prefix?: string;
};

type GeographyBreakdownResponse = {
  month: string;
  group_by: "postcode" | "icb_code";
  snomed_code: string | null;
  bnf_presentation_code: string | null;
  bnf_code_prefix: string | null;
  match_type: string;
  match_scope: string;
  limit: number;
  count: number;
  results: GeographyBreakdownRow[];
};

type TopProductsRow = {
  bnf_presentation_code: string;
  bnf_code_prefix: string;
  bnf_presentation_name: string;
  snomed_code: string;
  items: string;
  quantity: string;
  total_quantity: string;
  nic: string;
  actual_cost: string;
  source_row_count: number;
};

type TopProductsResponse = {
  month: string;
  postcode: string | null;
  icb_code: string | null;
  bnf_code_prefix: string | null;
  limit: number;
  ordering: string;
  count: number;
  results: TopProductsRow[];
};

type Mode = "national" | "local";

type LoadState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error"; message: string }
  | {
      status: "success";
      mode: Mode;
      nationalData?: GeographyBreakdownRow[];
      localData?: TopProductsRow[];
    };

function ToggleButton({
  active,
  children,
  onClick,
}: {
  active: boolean;
  children: React.ReactNode;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={[
        "rounded-xl px-3 py-1.5 text-xs font-medium transition",
        active
          ? "bg-gray-900 text-white"
          : "border border-gray-300 bg-white text-gray-700 hover:bg-gray-50",
      ].join(" ")}
    >
      {children}
    </button>
  );
}

export default function EpdGeographyBreakdownCard({
  context,
  month = "2026-01",
  postcode = "B43",
  limit = 4,
}: {
  context: EpdContext;
  month?: string;
  postcode?: string;
  limit?: number;
}) {
  const [mode, setMode] = useState<Mode>("national");
  const [state, setState] = useState<LoadState>({ status: "idle" });

  useEffect(() => {
    if (!context.bnfPrefix) {
      setState({ status: "idle" });
      return;
    }

    let isCancelled = false;

    async function loadCard() {
      setState({ status: "loading" });

      try {
        if (mode === "national") {
          const url =
            `/api/epd/geography-breakdown?month=${encodeURIComponent(month)}` +
            `&bnf_code_prefix=${encodeURIComponent(context.bnfPrefix ?? "")}` +
            `&group_by=${encodeURIComponent("postcode")}` +
            `&limit=${encodeURIComponent(String(limit))}`;

          const res = await fetch(url, {
            method: "GET",
            cache: "no-store",
          });

          if (!res.ok) {
            throw new Error(`Failed to load geography breakdown (${res.status})`);
          }

          const data = (await res.json()) as GeographyBreakdownResponse;

          if (!isCancelled) {
            setState({
              status: "success",
              mode: "national",
              nationalData: data.results ?? [],
            });
          }

          return;
        }

        // -----------------------------------------------------------
        // Local mode:
        // Show top products inside the selected postcode + BNF family.
        // This is more useful than grouping by postcode after already
        // filtering to a single postcode slice.
        // -----------------------------------------------------------
        const url =
          `/api/epd/top-products?month=${encodeURIComponent(month)}` +
          `&postcode=${encodeURIComponent(postcode)}` +
          `&bnf_code_prefix=${encodeURIComponent(context.bnfPrefix ?? "")}` +
          `&limit=${encodeURIComponent(String(limit))}` +
          `&ordering=${encodeURIComponent("-actual_cost")}`;

        const res = await fetch(url, {
          method: "GET",
          cache: "no-store",
        });

        if (!res.ok) {
          throw new Error(`Failed to load local slice (${res.status})`);
        }

        const data = (await res.json()) as TopProductsResponse;

        if (!isCancelled) {
          setState({
            status: "success",
            mode: "local",
            localData: data.results ?? [],
          });
        }
      } catch (error) {
        if (!isCancelled) {
          setState({
            status: "error",
            message:
              error instanceof Error
                ? error.message
                : "Failed to load geography card.",
          });
        }
      }
    }

    loadCard();

    return () => {
      isCancelled = true;
    };
  }, [context.bnfPrefix, month, postcode, limit, mode]);

  if (state.status === "idle") {
    return (
      <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
        Geography insight will appear here once a linked NHS product family is found.
      </div>
    );
  }

  if (state.status === "loading") {
    return (
      <div className="rounded-2xl border p-4 shadow-sm">
        <div className="flex items-center justify-between gap-3">
          <div className="font-semibold text-gray-800">Geography breakdown</div>
          <div className="flex gap-2">
            <ToggleButton active={mode === "national"} onClick={() => setMode("national")}>
              National
            </ToggleButton>
            <ToggleButton active={mode === "local"} onClick={() => setMode("local")}>
              Local
            </ToggleButton>
          </div>
        </div>

        <div className="mt-3 space-y-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="rounded-xl border px-3 py-3 animate-pulse">
              <div className="h-3 w-20 rounded bg-gray-200" />
              <div className="mt-2 h-3 w-28 rounded bg-gray-200" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (state.status === "error") {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 shadow-sm">
        Failed to load geography insight: {state.message}
      </div>
    );
  }

  const isNational = state.mode === "national";
  const nationalRows = state.nationalData ?? [];
  const localRows = state.localData ?? [];

  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      <div className="flex items-center justify-between gap-3">
        <div>
          <div className="font-semibold text-gray-800">Geography insight</div>
          <div className="text-[11px] text-gray-500">
            {isNational
              ? "Top postcode areas for this BNF family"
              : `Top products inside postcode ${postcode}`}
          </div>
        </div>

        <div className="flex gap-2">
          <ToggleButton active={mode === "national"} onClick={() => setMode("national")}>
            National
          </ToggleButton>
          <ToggleButton active={mode === "local"} onClick={() => setMode("local")}>
            Local
          </ToggleButton>
        </div>
      </div>

      <div className="mt-3 space-y-2">
        {isNational &&
          nationalRows.length > 0 &&
          nationalRows.map((row) => {
            const label = row.postcode ?? row.icb_code ?? "Unknown";

            return (
              <div
                key={label}
                className="flex items-center justify-between rounded-xl border px-3 py-2"
              >
                <div>
                  <div className="text-sm font-medium text-gray-800">{label}</div>
                  <div className="text-[11px] text-gray-500">
                    {row.distinct_presentations} products · {row.items} items
                  </div>
                </div>

                <div className="text-sm font-semibold text-gray-900">
                  £{row.actual_cost}
                </div>
              </div>
            );
          })}

        {!isNational &&
          localRows.length > 0 &&
          localRows.map((row) => (
            <div
              key={row.bnf_presentation_code}
              className="flex items-center justify-between rounded-xl border px-3 py-2"
            >
              <div>
                <div className="text-sm font-medium text-gray-800">
                  {row.bnf_presentation_name}
                </div>
                <div className="text-[11px] text-gray-500">
                  {row.items} items · qty {row.total_quantity}
                </div>
              </div>

              <div className="text-sm font-semibold text-gray-900">
                £{row.actual_cost}
              </div>
            </div>
          ))}

        {isNational && nationalRows.length === 0 && (
          <div className="rounded-xl border px-3 py-3 text-sm text-gray-600">
            No national geography data found for this BNF family.
          </div>
        )}

        {!isNational && localRows.length === 0 && (
          <div className="rounded-xl border px-3 py-3 text-sm text-gray-600">
            No local product data found for postcode {postcode}.
          </div>
        )}
      </div>
    </div>
  );
}