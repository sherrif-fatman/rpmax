"use client";

import { useMemo, useState } from "react";

type Option = { vppid: string; label: string };

export function VmppSearch({
  options,
  onSelect,
}: {
  options: Option[];
  onSelect: (vppid: string) => void;
}) {
  const [value, setValue] = useState(options[0]?.vppid ?? "");

  const selected = useMemo(
    () => options.find((o) => o.vppid === value),
    [options, value]
  );

  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label className="block text-sm font-medium text-gray-700">
            Drug Tariff listing
          </label>
          <select
            className="mt-1 w-full rounded-xl border px-3 py-2 text-sm"
            value={value}
            onChange={(e) => setValue(e.target.value)}
          >
            {options.map((o) => (
              <option key={o.vppid} value={o.vppid}>
                {o.label}
              </option>
            ))}
          </select>
          <p className="mt-1 text-xs text-gray-500">
            (Temporary dropdown — replace with predictive typeahead next.)
          </p>
        </div>

        <button
          className="rounded-xl bg-black px-4 py-2 text-sm font-medium text-white hover:opacity-90"
          onClick={() => onSelect(selected?.vppid ?? value)}
          disabled={!value}
        >
          Show Top 5
        </button>
      </div>
    </div>
  );
}
