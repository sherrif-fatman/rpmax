"use client";

import { useMemo, useState } from "react";
import { Top5Response } from "@/lib/types/rp";
import { formatPence } from "@/lib/money";

type QtyMap = Record<string, number>;

function clampQty(n: number) {
  if (!Number.isFinite(n)) return 1;
  return Math.max(1, Math.min(9999, Math.floor(n)));
}

export function Top5Table({
  data,
  onAdd,
}: {
  data: Top5Response;
  onAdd: (row: Top5Response["top5"][number], qty: number) => void;
}) {
  const { listing, top5 } = data;

  const [qtyByAppid, setQtyByAppid] = useState<QtyMap>(() => {
    const init: QtyMap = {};
    for (const r of top5) init[r.appid] = 1;
    return init;
  });

  const setQty = (appid: string, next: number) => {
    setQtyByAppid((m) => ({ ...m, [appid]: clampQty(next) }));
  };

  // ✅ Find the "best" row by highest residual per pack (pence)
  const bestAppId = useMemo(() => {
    if (!top5?.length) return null;

    let best: { appid: string; residual: number } | null = null;

    for (const row of top5) {
      const r = row.residual_profit_per_pack_pence;
      if (typeof r !== "number") continue;

      if (!best || r > best.residual) {
        best = { appid: row.appid, residual: r };
      }
    }

    return best?.appid ?? null;
  }, [top5]);

  function formatPayCategory(code?: string | null): string {
    if (!code) return "—";
    return code; // already "A", "C", "M", or "H"
  }

  return (
    <div className="space-y-4">
      {/* Listing header */}
      <div className="rounded-2xl border p-4 shadow-sm">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
          <p className="text-sm text-gray-600">
                DT Price:{" "}
                <span className="font-medium">
                  {formatPence(
                    listing.is_concession
                      ? listing.dt_effective_price_pence
                      : listing.dt_price_pence
                  )}
                </span>

                {listing.is_concession && (
                  <span className="ml-2 inline-flex items-center rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
                    Concession
                  </span>
                )}

                {" "}• Category:{" "}
                <span className="font-medium">Cat {formatPayCategory(listing.pay_catcd)}</span>
                </p>

          </div>

          <div className="text-xs text-gray-500">VPPID: {listing.vppid}</div>
        </div>
      </div>

      {/* Top 5 table */}
      <div className="overflow-hidden rounded-2xl border shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-gray-50 text-xs text-gray-600">
              <tr>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Supplier</th>
                <th className="px-4 py-3">Purchase</th>
                <th className="px-4 py-3">Residual</th>
                <th className="px-4 py-3">GTIN</th>
                <th className="px-4 py-3">Qty</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>

            <tbody className="divide-y">
              {top5.map((row) => {
                const residualP = row.residual_profit_per_pack_pence ?? 0;
                const isPositive = residualP >= 0;
                const isNegative = residualP < 0;
                const qty = qtyByAppid[row.appid] ?? 1;
                const isBest = bestAppId === row.appid;

                return (
                  <tr
                    key={row.appid}
                    className={[
                      "align-middle hover:bg-gray-50",
                      isBest ? "bg-green-50 ring-1 ring-inset ring-green-200" : "",
                    ].join(" ")}
                  >
                    <td className="px-4 py-3 font-medium">
                      <div className="flex items-center gap-2">
                        <span>{row.product_name}</span>
                        {isBest && (
                          <span className="rounded-full bg-green-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                            Best
                          </span>
                        )}
                      </div>
                    </td>

                    <td className="px-4 py-3">{row.supplier ?? "—"}</td>

                    <td className="px-4 py-3">
                      {formatPence(row.purchase_price_pence)}
                    </td>

                    <td
                        className={[
                          "px-4 py-3 font-semibold",
                          residualP === 0
                            ? "text-gray-700"
                            : isPositive
                            ? "text-green-700"
                            : "text-red-700",
                        ].join(" ")}
                      >
                        <div className="flex flex-col">
                          <span>{formatPence(row.residual_profit_per_pack_pence)}</span>

                          {isNegative && (
                            <span className="mt-1 inline-flex w-fit items-center rounded-md bg-amber-50 px-2 py-1 text-[11px] font-medium text-amber-800">
                              ⚠ Negative Margin Line
                            </span>
                          )}
                        </div>
                      </td>

                    <td className="px-4 py-3 text-xs text-gray-600">
                      {row.gtin ?? "—"}
                    </td>

                    {/* Qty selector */}
                    <td className="px-4 py-3">
                      <div className="inline-flex items-center rounded-xl border bg-white">
                        <button
                          type="button"
                          className="px-3 py-2 text-sm"
                          onClick={() => setQty(row.appid, qty - 1)}
                          aria-label="Decrease quantity"
                        >
                          −
                        </button>

                        <input
                          className="w-16 border-x px-2 py-2 text-center text-sm outline-none"
                          inputMode="numeric"
                          value={qty}
                          onChange={(e) => {
                            const n = Number(e.target.value);
                            setQty(row.appid, Number.isFinite(n) ? n : 1);
                          }}
                          onBlur={() =>
                            setQty(row.appid, qtyByAppid[row.appid] ?? 1)
                          }
                        />

                        <button
                          type="button"
                          className="px-3 py-2 text-sm"
                          onClick={() => setQty(row.appid, qty + 1)}
                          aria-label="Increase quantity"
                        >
                          +
                        </button>
                      </div>
                    </td>

                    {/* Add button */}
                    <td className="px-4 py-3">
                      <button
                        className="rounded-xl bg-black px-3 py-2 text-xs font-medium text-white hover:opacity-90"
                        onClick={() => onAdd(row, qty)}
                      >
                        Add to List
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <p className="text-xs text-gray-500">
        Residual (per pack) = DT Price − Purchase Price.
      </p>
    </div>
  );
}



