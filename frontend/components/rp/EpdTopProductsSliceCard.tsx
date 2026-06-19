"use client";

import { useEffect, useState } from "react";
import type { EpdContext } from "@/lib/types/epd-context";
import Link from "next/link";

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

type LoadState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "success"; data: TopProductsRow[] };

export default function EpdTopProductsSliceCard({
  context,
  month = "2026-01",
  postcode = "B43",
  limit = 5,
}: {
  context: EpdContext;
  month?: string;
  postcode?: string;
  limit?: number;
}) {
  const [state, setState] = useState<LoadState>({ status: "idle" });

  useEffect(() => {
    // ---------------------------------------------------------------
    // This panel is driven by the linked BNF family context.
    // If we do not yet have a linked family, stay idle.
    // ---------------------------------------------------------------
    if (!context.bnfPrefix) {
      setState({ status: "idle" });
      return;
    }

    let isCancelled = false;

    async function loadTopProducts() {
      setState({ status: "loading" });

      try {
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
          throw new Error(`Failed to load top products (${res.status})`);
        }

        const data = (await res.json()) as TopProductsResponse;

        if (!isCancelled) {
          setState({ status: "success", data: data.results ?? [] });
        }
      } catch (error) {
        if (!isCancelled) {
          setState({
            status: "error",
            message:
              error instanceof Error
                ? error.message
                : "Failed to load top products.",
          });
        }
      }
    }

    loadTopProducts();

    return () => {
      isCancelled = true;
    };
  }, [context.bnfPrefix, month, postcode, limit]);

  if (state.status === "idle") {
    return (
      <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
        Top products will appear here once a linked NHS product family is found.
      </div>
    );
  }

  if (state.status === "loading") {
    return (
      <div className="rounded-2xl border p-4 shadow-sm">
        <div className="flex items-center justify-between gap-3">
          <div className="font-semibold text-gray-800">Top products in current slice</div>
        </div>

        <div className="mt-3 space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="rounded-xl border p-3 animate-pulse">
              <div className="h-3 w-40 rounded bg-gray-200" />
              <div className="mt-2 h-3 w-24 rounded bg-gray-200" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (state.status === "error") {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 shadow-sm">
        Failed to load top products: {state.message}
      </div>
    );
  }

  if (state.data.length === 0) {
    return (
      <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
        No top-product data found for the current for this BNF family.
      </div>
    );
  }

  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      <div className="flex items-center justify-between gap-3">
        <div className="font-semibold text-gray-800">
            Top products for this BNF family
        </div>

        {context.bnfPrefix ? (
            <Link
            href={`/rp/epd/top-products?bnf_code_prefix=${encodeURIComponent(
                context.bnfPrefix
              )}&postcode=${encodeURIComponent(
                postcode
              )}&month=${encodeURIComponent(month)}`}
            >
            View all
            </Link>
        ) : (
            <span className="text-xs text-gray-400">No link available</span>
        )}
        </div>

      <div className="mt-3 overflow-hidden rounded-xl border">
        <table className="w-full text-xs">
          <thead className="bg-gray-50 text-left text-gray-500">
            <tr>
              <th className="px-3 py-2 font-medium">Product</th>
              <th className="px-3 py-2 font-medium">Actual cost</th>
              <th className="px-3 py-2 font-medium">Items</th>
              <th className="px-3 py-2 font-medium">Total qty</th>
            </tr>
          </thead>

          <tbody>
            {state.data.map((row) => (
              <tr key={row.bnf_presentation_code} className="border-t">
                <td className="px-3 py-2 font-medium text-gray-800">
                  {row.bnf_presentation_name}
                </td>
                <td className="px-3 py-2">£{row.actual_cost}</td>
                <td className="px-3 py-2">{row.items}</td>
                <td className="px-3 py-2">{row.total_quantity}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}