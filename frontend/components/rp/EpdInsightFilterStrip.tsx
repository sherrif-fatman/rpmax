"use client";

import type { EpdContext } from "@/lib/types/epd-context";
import type { EpdFilters } from "@/lib/types/epd-filters";

export default function EpdInsightFilterStrip({
  context,
  filters,
  onChange,
}: {
  context: EpdContext;
  filters: EpdFilters;
  onChange: (next: EpdFilters) => void;
}) {
  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-gray-500">
            Postcode
          </label>
          <input
            className="w-full rounded-xl border bg-gray-50 px-3 py-2 text-sm text-gray-800 outline-none focus:ring"
            value={filters.postcode}
            onChange={(e) =>
              onChange({
                ...filters,
                postcode: e.target.value,
              })
            }
            placeholder="e.g. B43"
          />
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-gray-500">
            Month
          </label>
          <input
                type="month"
                className="w-full rounded-xl border bg-gray-50 px-3 py-2 text-sm text-gray-800 outline-none focus:ring"
                value={filters.month}
                onChange={(e) =>
                    onChange({
                    ...filters,
                    month: e.target.value,
                    })
                }
            />
        </div>

        <div className="mt-2 col-span-2 w-full rounded-xl border bg-gray-50 px-3 py-2">
          <div className="text-[10px] uppercase tracking-wide text-gray-500">
            Selected listing
          </div>
          <div className="mt-1 text-sm font-medium text-gray-800">
            {context.name || "No product selected"}
          </div>
        </div>
      </div>

      <div className="mt-2 space-y-1 text-[11px] text-gray-500">
            <div className="font-medium text-gray-700">
                Linked NHS market view
            </div>
            <p>
                Based on the selected Drug Tariff listing. You can adjust postcode and month.
            </p>
            </div>

      {context.bnfPrefix && (
        <div className="mt-2 text-[11px] text-gray-600">
          BNF family: <span className="font-medium">{context.bnfPrefix}</span>
        </div>
      )}
    </div>
  );
}