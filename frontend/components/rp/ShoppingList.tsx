//produces a lsit fo selections made by the pharmacist for follow up with the cheapest supplier

"use client";

import { formatPence } from "@/lib/money";
import { downloadCsv } from "@/lib/csv";

export type ListItem = {
  key: string;
  vppid: string;
  listingName: string | null;

  appid: string;
  gtin: string | null;
  supplier: string | null;
  productName: string;

  qty: number;

  reimbursementPerPackPence: number; // dt_price_pence
  purchasePerPackPence: number;
  residualPerPackPence: number;
};

export function ShoppingList({
  items,
  onRemove,
  onUpdateQty,
  onClear,
}: {
  items: ListItem[];
  onRemove: (key: string) => void;
  onUpdateQty: (key: string, qty: number) => void;
  onClear: () => void;
}) {
  const totalResidual = items.reduce((sum, i) => sum + i.qty * i.residualPerPackPence, 0);
  const totalReimbursement = items.reduce(
    (sum, i) => sum + i.qty * i.reimbursementPerPackPence,
    0
  );
  const totalPurchase = items.reduce((sum, i) => sum + i.qty * i.purchasePerPackPence, 0);
  const totalQty = items.reduce((sum, i) => sum + i.qty, 0);

  const avgResidualPerPack = totalQty > 0 ? Math.round(totalResidual / totalQty) : 0;
  const residualIsPositive = totalResidual >= 0;

  const totalMarginPct = totalReimbursement > 0 ? (totalResidual / totalReimbursement) * 100 : 0;

  function exportCsv() {
    const header = [
      "Listing",
      "Product",
      "Supplier",
      "GTIN",
      "Qty",
      "Reimbursement/pack (£)",
      "Purchase/pack (£)",
      "Residual/pack (£)",
      "Margin (%)",
      "Reimbursement total (£)",
      "Purchase total (£)",
      "Residual total (£)",
      "VPPID",
      "APPID",
    ];

    const pounds = (pence: number) => (pence / 100).toFixed(2);

    const rows = items.map((i) => {
      const reimbTotal = i.qty * i.reimbursementPerPackPence;
      const purchaseTotal = i.qty * i.purchasePerPackPence;
      const residualTotal = i.qty * i.residualPerPackPence;

      const marginPct =
        i.reimbursementPerPackPence > 0
          ? (i.residualPerPackPence / i.reimbursementPerPackPence) * 100
          : 0;

      return [
        i.listingName ?? "",
        i.productName,
        i.supplier ?? "",
        i.gtin ?? "",
        i.qty,
        pounds(i.reimbursementPerPackPence),
        pounds(i.purchasePerPackPence),
        pounds(i.residualPerPackPence),
        marginPct.toFixed(1),
        pounds(reimbTotal),
        pounds(purchaseTotal),
        pounds(residualTotal),
        i.vppid,
        i.appid,
      ];
    });

    rows.push([
      "TOTALS",
      "",
      "",
      "",
      totalQty,
      "",
      "",
      "",
      totalMarginPct.toFixed(1),
      pounds(totalReimbursement),
      pounds(totalPurchase),
      pounds(totalResidual),
      "",
      "",
    ]);

    const today = new Date().toISOString().slice(0, 10);
    downloadCsv(`rp-shopping-list-${today}.csv`, [header, ...rows]);
  }

  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      {/* Header */}
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-lg font-semibold">Shopping List</h3>

        <div className="flex items-center gap-3">
          <div className="text-sm font-semibold">
            Total residual:{" "}
            <span className={residualIsPositive ? "text-green-700" : "text-red-700"}>
              {formatPence(totalResidual)}
            </span>
          </div>

          <button
            className="rounded-xl border px-3 py-2 text-xs font-medium hover:bg-gray-50"
            onClick={onClear}
            type="button"
            title="Remove all items"
          >
            Clear list
          </button>

          <button
            className="rounded-xl border px-3 py-2 text-xs font-medium hover:bg-gray-50"
            onClick={exportCsv}
            type="button"
            title="Download CSV"
          >
            Export CSV
          </button>
        </div>
      </div>

      {/* Summary panel */}
      <div className="mt-3 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <div className="min-w-0 rounded-2xl border p-3 shadow-sm">
          <div className="text-xs text-gray-500">Total reimbursement</div>
          <div className="mt-1 text-lg font-semibold">{formatPence(totalReimbursement)}</div>
        </div>

        <div className="min-w-0 rounded-2xl border p-3 shadow-sm">
          <div className="text-xs text-gray-500">Total purchase cost</div>
          <div className="mt-1 text-lg font-semibold">{formatPence(totalPurchase)}</div>
        </div>

        <div className="min-w-0 rounded-2xl border p-3 shadow-sm">
          <div className="text-xs text-gray-500">Total residual profit</div>
          <div
            className={[
              "mt-1 text-lg font-semibold",
              residualIsPositive ? "text-green-700" : "text-red-700",
            ].join(" ")}
          >
            {formatPence(totalResidual)}
          </div>
        </div>

        <div className="min-w-0 rounded-2xl border p-3 shadow-sm">
          <div className="text-xs text-gray-500">Total packs</div>
          <div className="mt-1 text-lg font-semibold">{totalQty.toLocaleString("en-GB")}</div>
        </div>

        <div className="min-w-0 rounded-2xl border p-3 shadow-sm">
          <div className="text-xs text-gray-500">Avg residual / pack</div>
          <div className="mt-1 text-lg font-semibold">{formatPence(avgResidualPerPack)}</div>
        </div>
      </div>

      {/* List / Empty state */}
      {items.length === 0 ? (
        <p className="mt-2 text-sm text-gray-600">
          No items yet. Add an option from the Top 5 table.
        </p>
      ) : (
        <>
          {/* ✅ MOBILE: Card layout */}
          <div className="mt-4 space-y-3 md:hidden">
            {items.map((i) => {
              const reimbTotal = i.qty * i.reimbursementPerPackPence;
              const purchaseTotal = i.qty * i.purchasePerPackPence;
              const residualTotal = i.qty * i.residualPerPackPence;

              const marginPct =
                i.reimbursementPerPackPence > 0
                  ? (i.residualPerPackPence / i.reimbursementPerPackPence) * 100
                  : 0;

              return (
                <div key={i.key} className="rounded-2xl border p-3 shadow-sm">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="font-semibold leading-snug">{i.productName}</div>
                      <div className="mt-1 text-xs text-gray-600">{i.supplier ?? "—"}</div>
                      <div className="text-xs text-gray-500">GTIN: {i.gtin ?? "—"}</div>
                      <div className="mt-1 text-xs text-gray-500">
                        {i.listingName ?? "—"} • VPPID: {i.vppid}
                      </div>
                    </div>

                    <button
                      className="shrink-0 rounded-lg border px-2 py-1 text-xs hover:bg-gray-50"
                      onClick={() => onRemove(i.key)}
                      type="button"
                    >
                      Remove
                    </button>
                  </div>

                  <div className="mt-3 flex items-center justify-between gap-3">
                    <div className="text-xs text-gray-500">Qty</div>
                    <input
                      className="w-24 rounded-lg border px-2 py-1 text-center text-sm"
                      inputMode="numeric"
                      value={i.qty}
                      onChange={(e) => {
                        const n = Number(e.target.value);
                        onUpdateQty(i.key, Number.isFinite(n) ? Math.max(1, Math.floor(n)) : 1);
                      }}
                    />
                  </div>

                  <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
                    <div className="rounded-xl border p-2">
                      <div className="text-gray-500">Reimb</div>
                      <div className="font-semibold">{formatPence(reimbTotal)}</div>
                    </div>
                    <div className="rounded-xl border p-2">
                      <div className="text-gray-500">Purchase</div>
                      <div className="font-semibold">{formatPence(purchaseTotal)}</div>
                    </div>
                    <div className="rounded-xl border p-2">
                      <div className="text-gray-500">Residual</div>
                      <div className="font-semibold">{formatPence(residualTotal)}</div>
                    </div>
                  </div>

                  <div className="mt-3 text-xs font-semibold">
                    Margin:{" "}
                    <span className={marginPct >= 0 ? "text-green-700" : "text-red-700"}>
                      {marginPct.toFixed(1)}%
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          {/* ✅ DESKTOP: Table layout */}
          <div className="mt-3 hidden overflow-x-auto md:block">
            <table className="min-w-full text-left text-sm">
              <thead className="bg-gray-50 text-xs text-gray-600">
                <tr>
                  <th className="px-3 py-2">Item</th>
                  <th className="px-3 py-2">Supplier</th>
                  <th className="px-3 py-2">GTIN</th>
                  <th className="px-3 py-2">Qty</th>
                  <th className="px-3 py-2">Reimb. total</th>
                  <th className="px-3 py-2">Purchase total</th>
                  <th className="px-3 py-2">Residual total</th>
                  <th className="px-3 py-2">Margin %</th>
                  <th className="px-3 py-2"></th>
                </tr>
              </thead>

              <tbody className="divide-y">
                {items.map((i) => {
                  const reimbTotal = i.qty * i.reimbursementPerPackPence;
                  const purchaseTotal = i.qty * i.purchasePerPackPence;
                  const residualTotal = i.qty * i.residualPerPackPence;

                  const marginPct =
                    i.reimbursementPerPackPence > 0
                      ? (i.residualPerPackPence / i.reimbursementPerPackPence) * 100
                      : 0;

                  return (
                    <tr key={i.key} className="hover:bg-gray-50">
                      <td className="px-3 py-2">
                        <div className="font-medium">{i.productName}</div>
                        <div className="text-xs text-gray-500">
                          {i.listingName ?? "—"} • VPPID: {i.vppid}
                        </div>
                      </td>

                      <td className="px-3 py-2">{i.supplier ?? "—"}</td>
                      <td className="px-3 py-2 text-xs text-gray-600">{i.gtin ?? "—"}</td>

                      <td className="px-3 py-2">
                        <input
                          className="w-20 rounded-lg border px-2 py-1 text-center text-sm"
                          inputMode="numeric"
                          value={i.qty}
                          onChange={(e) => {
                            const n = Number(e.target.value);
                            onUpdateQty(
                              i.key,
                              Number.isFinite(n) ? Math.max(1, Math.floor(n)) : 1
                            );
                          }}
                        />
                      </td>

                      <td className="px-3 py-2">{formatPence(reimbTotal)}</td>
                      <td className="px-3 py-2">{formatPence(purchaseTotal)}</td>
                      <td className="px-3 py-2 font-semibold">{formatPence(residualTotal)}</td>

                      <td
                        className={[
                          "px-3 py-2 font-semibold",
                          marginPct >= 0 ? "text-green-700" : "text-red-700",
                        ].join(" ")}
                      >
                        {marginPct.toFixed(1)}%
                      </td>

                      <td className="px-3 py-2">
                        <button
                          className="rounded-lg border px-2 py-1 text-xs hover:bg-gray-50"
                          onClick={() => onRemove(i.key)}
                          type="button"
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>

              <tfoot className="bg-gray-50">
                <tr className="text-sm font-semibold">
                  <td className="px-3 py-2" colSpan={4}>
                    Totals
                  </td>
                  <td className="px-3 py-2">{formatPence(totalReimbursement)}</td>
                  <td className="px-3 py-2">{formatPence(totalPurchase)}</td>
                  <td className="px-3 py-2">{formatPence(totalResidual)}</td>
                  <td className="px-3 py-2">{totalMarginPct.toFixed(1)}%</td>
                  <td className="px-3 py-2"></td>
                </tr>
              </tfoot>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
