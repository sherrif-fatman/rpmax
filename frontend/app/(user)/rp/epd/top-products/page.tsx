"use client";

import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";

type ProductRow = {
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
  bnf_presentation_code: string | null;
  name_contains: string | null;
  limit: number;
  ordering: string;
  count: number;
  results: ProductRow[];
};

type SearchResult = {
  bnf_presentation_code: string;
  bnf_code_prefix: string;
  bnf_presentation_name: string;
  snomed_code: string;
  usage_count: number;
};

function formatCurrency(value: string | number | null | undefined): string {
  const num = Number(value ?? 0);
  if (!Number.isFinite(num)) return "£0.00";

  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency: "GBP",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

function formatNumber(value: string | number | null | undefined): string {
  const num = Number(value ?? 0);
  if (!Number.isFinite(num)) return "0";

  return new Intl.NumberFormat("en-GB").format(num);
}

export default function EpdTopProductsPage() {
  const searchParams = useSearchParams();

  const initialMonth = searchParams.get("month") || "2026-01";
  const initialPostcode = searchParams.get("postcode") || "B43";
  const initialBnfPrefix = searchParams.get("bnf_code_prefix") || "";
  const initialName = searchParams.get("name") || "";

  const [month, setMonth] = useState(initialMonth);
  const [postcode, setPostcode] = useState(initialPostcode);
  const [bnfPrefix, setBnfPrefix] = useState(initialBnfPrefix);
  const [nameContains, setNameContains] = useState(initialName);
  const [ordering, setOrdering] = useState("-actual_cost");
  const [selectedPresentationCode, setSelectedPresentationCode] = useState("");

  const [rows, setRows] = useState<ProductRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);

  useEffect(() => {
    if (!bnfPrefix || !searchQuery.trim()) {
      setSearchResults([]);
      return;
    }

    let cancelled = false;

    async function runSearch() {
      setSearchLoading(true);
      try {
        const url =
          `/api/epd/product-search?q=${encodeURIComponent(searchQuery.trim())}` +
          `&bnf_code_prefix=${encodeURIComponent(bnfPrefix)}` +
          `&limit=8`;

        const res = await fetch(url, { cache: "no-store" });
        if (!res.ok) throw new Error(`Search failed (${res.status})`);

        const data = await res.json();
        if (!cancelled) {
          setSearchResults(Array.isArray(data.results) ? data.results : []);
        }
      } catch {
        if (!cancelled) setSearchResults([]);
      } finally {
        if (!cancelled) setSearchLoading(false);
      }
    }

    const handle = window.setTimeout(runSearch, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(handle);
    };
  }, [searchQuery, bnfPrefix]);

  useEffect(() => {
    if (!bnfPrefix) {
      setRows([]);
      return;
    }

    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);

      try {
        const params = new URLSearchParams({
          month,
          postcode,
          bnf_code_prefix: bnfPrefix,
          limit: "100",
          ordering,
        });

        if (nameContains.trim()) {
          params.set("name_contains", nameContains.trim());
        }

        if (selectedPresentationCode) {
          params.set("bnf_presentation_code", selectedPresentationCode);
        }

        const res = await fetch(`/api/epd/top-products?${params.toString()}`, {
          cache: "no-store",
        });

        if (!res.ok) {
          throw new Error(`Failed to load top products (${res.status})`);
        }

        const data = (await res.json()) as TopProductsResponse;

        if (!cancelled) {
          setRows(Array.isArray(data.results) ? data.results : []);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load results.");
          setRows([]);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();

    return () => {
      cancelled = true;
    };
  }, [month, postcode, bnfPrefix, nameContains, selectedPresentationCode, ordering]);

  const title = useMemo(() => {
    if (nameContains.trim()) {
      return `Top products for "${nameContains.trim()}" in this BNF family`;
    }
    return "Top products for this BNF family";
  }, [nameContains]);

  return (
    <main className="mx-auto max-w-[1600px] p-4 sm:p-6">
      <header className="space-y-2">
        <h1 className="text-2xl font-semibold">{title}</h1>
        <p className="text-sm text-gray-600">
          Start with a broad BNF family view, then narrow by name or select an exact product presentation.
        </p>
      </header>

      <section className="mt-6 rounded-2xl border p-4 shadow-sm">
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-gray-500">
              BNF family
            </label>
            <input
              className="w-full rounded-xl border px-3 py-2 text-sm"
              value={bnfPrefix}
              onChange={(e) => setBnfPrefix(e.target.value)}
              placeholder="e.g. 0209000"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-gray-500">
              Postcode
            </label>
            <input
              className="w-full rounded-xl border px-3 py-2 text-sm"
              value={postcode}
              onChange={(e) => setPostcode(e.target.value)}
              placeholder="e.g. B43"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-gray-500">
              Month
            </label>
            <input
              type="month"
              className="w-full rounded-xl border px-3 py-2 text-sm"
              value={month}
              onChange={(e) => setMonth(e.target.value)}
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-gray-500">
              Filter by drug name
            </label>
            <input
              className="w-full rounded-xl border px-3 py-2 text-sm"
              value={nameContains}
              onChange={(e) => {
                setNameContains(e.target.value);
                setSelectedPresentationCode("");
              }}
              placeholder='e.g. Aspirin'
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-gray-500">
              Order by
            </label>
            <select
              className="w-full rounded-xl border px-3 py-2 text-sm"
              value={ordering}
              onChange={(e) => setOrdering(e.target.value)}
            >
              <option value="-actual_cost">Actual cost</option>
              <option value="-nic">NIC</option>
              <option value="-items">Items</option>
              <option value="-quantity">Quantity</option>
              <option value="-total_quantity">Total quantity</option>
            </select>
          </div>
        </div>

        <div className="mt-4">
          <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-gray-500">
            Select exact product presentation (optional)
          </label>
          <input
            className="w-full rounded-xl border px-3 py-2 text-sm"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Start typing a product name within this BNF family..."
          />

          {searchLoading && (
            <div className="mt-2 text-sm text-gray-500">Searching presentations…</div>
          )}

          {!searchLoading && searchResults.length > 0 && (
            <div className="mt-2 overflow-hidden rounded-xl border bg-white">
              {searchResults.map((item) => (
                <button
                  key={item.bnf_presentation_code}
                  type="button"
                  className="block w-full border-b px-3 py-2 text-left text-sm hover:bg-gray-50"
                  onClick={() => {
                    setSelectedPresentationCode(item.bnf_presentation_code);
                    setSearchQuery(item.bnf_presentation_name);
                  }}
                >
                  <div className="font-medium text-gray-800">
                    {item.bnf_presentation_name}
                  </div>
                  <div className="text-xs text-gray-500">
                    {item.bnf_presentation_code}
                  </div>
                </button>
              ))}
            </div>
          )}

          {selectedPresentationCode && (
            <button
              type="button"
              className="mt-2 rounded-xl border px-3 py-2 text-sm hover:bg-gray-50"
              onClick={() => {
                setSelectedPresentationCode("");
                setSearchQuery("");
              }}
            >
              Clear exact presentation
            </button>
          )}
        </div>
      </section>

      <section className="mt-6 rounded-2xl border p-4 shadow-sm">
  {loading && <div className="text-sm text-gray-600">Loading results…</div>}

  {error && (
    <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
      {error}
    </div>
  )}

  {!loading && !error && rows.length === 0 && (
    <div className="text-sm text-gray-600">No results found for the current filters.</div>
  )}

{!loading && !error && rows.length > 0 && (
  <>
    <div className="mb-3 text-sm text-gray-600">
      Showing <span className="font-medium">{formatNumber(rows.length)}</span> results
    </div>

    <div className="overflow-x-auto">
      <table className="min-w-full text-left text-sm">
        <thead className="bg-gray-50 text-xs text-gray-600">
          <tr>
            <th className="px-4 py-3">Product</th>
            <th className="px-4 py-3">Actual cost</th>
            <th className="px-4 py-3">NIC</th>
            <th className="px-4 py-3">Items</th>
            <th className="px-4 py-3">Total qty</th>
            <th className="px-4 py-3">BNF code</th>
          </tr>
        </thead>

        <tbody className="divide-y">
          {rows.map((row, index) => {
            const isTopRow = index === 0;

            return (
              <tr
                key={row.bnf_presentation_code}
                className={[
                  "align-middle hover:bg-gray-50",
                  isTopRow ? "bg-amber-50 ring-1 ring-inset ring-amber-200" : "",
                ].join(" ")}
              >
                <td className="px-4 py-3">
                  <div className="flex items-center gap-2">
                    <div className="font-semibold text-gray-900">
                      {row.bnf_presentation_name}
                    </div>

                    {isTopRow && (
                      <span className="rounded-full bg-amber-500 px-2 py-0.5 text-[10px] font-semibold text-white">
                        Top
                      </span>
                    )}
                  </div>

                  <div className="mt-1 text-xs text-gray-500">
                    SNOMED: {row.snomed_code || "—"}
                  </div>
                </td>

                <td className="px-4 py-3 font-medium text-gray-900">
                  {formatCurrency(row.actual_cost)}
                </td>

                <td className="px-4 py-3 text-gray-700">
                  {formatCurrency(row.nic)}
                </td>

                <td className="px-4 py-3 text-gray-700">
                  {formatNumber(row.items)}
                </td>

                <td className="px-4 py-3 text-gray-700">
                  {formatNumber(row.total_quantity)}
                </td>

                <td className="px-4 py-3 text-xs text-gray-500">
                  {row.bnf_presentation_code}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
    </>
  )}
</section>
    </main>
  );
}