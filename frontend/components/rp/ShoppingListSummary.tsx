"use client";

import { formatPence } from "@/lib/money";
import type { ListItem } from "@/components/rp/ShoppingList";

function alpha(a: string, b: string) {
  return a.localeCompare(b, "en", { sensitivity: "base" });
}

type SummaryRow = {
  name: string;
  qty: number;
  residualTotalPence: number;
};

export function ShoppingListSummary({
  items,
  onOpen,
}: {
  items: ListItem[];
  onOpen: () => void;
}) {
  const grouped = new Map<string, SummaryRow>();

  for (const i of items) {
    const name = (i.listingName ?? i.productName).trim();
    const residualPerPackPence = i.reimbursementPerPackPence - i.purchasePerPackPence;
    const residualTotal = i.qty * residualPerPackPence;

    const existing = grouped.get(name);
    if (!existing) {
      grouped.set(name, { name, qty: i.qty, residualTotalPence: residualTotal });
    } else {
      existing.qty += i.qty;
      existing.residualTotalPence += residualTotal;
    }
  }

  const rows = Array.from(grouped.values()).sort((a, b) => alpha(a.name, b.name));

  const totalResidual = items.reduce(
    (sum, i) => sum + i.qty * (i.reimbursementPerPackPence - i.purchasePerPackPence),
    0
  );

  const residualIsPositive = totalResidual >= 0;

  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      <div className="flex items-center justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-lg font-semibold">Shopping List</h3>
          <div className="mt-1 text-sm font-semibold">
            Total residual:{" "}
            <span className={residualIsPositive ? "text-green-700" : "text-red-700"}>
              {formatPence(totalResidual)}
            </span>
          </div>
        </div>

        <button
          type="button"
          className="shrink-0 rounded-xl border px-3 py-2 text-xs font-medium hover:bg-gray-50 disabled:opacity-50"
          onClick={onOpen}
          disabled={items.length === 0}
        >
          View full list
        </button>
      </div>

      {rows.length === 0 ? (
        <p className="mt-3 text-sm text-gray-600">
          No items yet. Add items from the Top 5 table.
        </p>
      ) : (
        <div className="mt-3">
          <div className="max-h-[520px] overflow-auto rounded-xl border">
            <ul className="divide-y">
              {rows.map((r) => {
                const pos = r.residualTotalPence >= 0;
                return (
                  <li key={r.name} className="flex items-start justify-between gap-3 px-3 py-2">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-medium">{r.name}</div>
                      <div className="mt-0.5 text-xs text-gray-500">
                        Qty:{" "}
                        <span className="font-semibold text-gray-800">
                          {r.qty.toLocaleString("en-GB")}
                        </span>
                      </div>
                    </div>

                    <div className="shrink-0 text-right">
                      <div className="text-[11px] text-gray-500">Retained Profit</div>
                      <div
                        className={[
                          "text-sm font-semibold",
                          pos ? "text-green-700" : "text-red-700",
                        ].join(" ")}
                      >
                        {formatPence(r.residualTotalPence)}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          </div>

          <p className="mt-2 text-xs text-gray-500">
            Summary groups by listing (A–Z). Full details available in “View full list”.
          </p>
        </div>
      )}
    </div>
  );
}
