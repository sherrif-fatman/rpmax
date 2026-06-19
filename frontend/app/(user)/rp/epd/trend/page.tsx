"use client";

import { useEffect, useMemo, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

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

type ProductSearchResult = {
  bnf_presentation_code: string;
  bnf_code_prefix: string;
  bnf_presentation_name: string;
  snomed_code: string;
  usage_count: number;
};

type ProductSearchResponse = {
  query: string;
  bnf_code_prefix: string | null;
  limit: number;
  count: number;
  results: ProductSearchResult[];
};

type Metric =
  | "actualCost"
  | "items"
  | "totalQuantity"
  | "costPerItem"
  | "quantityPerItem"
  | "costPerUnit";

type DerivedRow = {
  month: string;
  monthLabel: string;
  actualCost: number;
  items: number;
  totalQuantity: number;
  costPerItem: number;
  quantityPerItem: number;
  costPerUnit: number;
};

type CombinedChartRow = {
  month: string;
  monthLabel: string;
  localActualCost: number | null;
  nationalActualCost: number | null;
  localItems: number | null;
  nationalItems: number | null;
  localTotalQuantity: number | null;
  nationalTotalQuantity: number | null;
  localCostPerItem: number | null;
  nationalCostPerItem: number | null;
  localQuantityPerItem: number | null;
  nationalQuantityPerItem: number | null;
  localCostPerUnit: number | null;
  nationalCostPerUnit: number | null;
};

type SummaryCard = {
  label: string;
  localValue: string;
  nationalValue: string;
  diffPercent?: number | null;
  sharePercent?: number | null;
};

function formatCurrency(value: number): string {
  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency: "GBP",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
}

function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-GB").format(value);
}

function formatDecimal(value: number, digits = 2): string {
  return new Intl.NumberFormat("en-GB", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

function formatMonthLabel(value: string): string {
  const [year, month] = value.split("-");
  const date = new Date(Number(year), Number(month) - 1, 1);

  return new Intl.DateTimeFormat("en-GB", {
    month: "short",
    year: "numeric",
  }).format(date);
}

function safeDivide(a: number, b: number): number {
  if (!b) return 0;
  return a / b;
}

function getMetricLabel(metric: Metric): string {
  switch (metric) {
    case "actualCost":
      return "Actual cost";
    case "items":
      return "Items";
    case "totalQuantity":
      return "Total quantity";
    case "costPerItem":
      return "Cost per item";
    case "quantityPerItem":
      return "Quantity per item";
    case "costPerUnit":
      return "Cost per unit";
    default:
      return metric;
  }
}

function getMetricDescription(metric: Metric): string {
  switch (metric) {
    case "actualCost":
      return "Total monthly NHS spend";
    case "items":
      return "Number of prescribed items";
    case "totalQuantity":
      return "Total quantity dispensed";
    case "costPerItem":
      return "Average cost per prescribed item";
    case "quantityPerItem":
      return "Average quantity per prescribed item";
    case "costPerUnit":
      return "Average cost per dispensed unit";
    default:
      return "";
  }
}

function formatMetricValue(metric: Metric, value: number): string {
  if (metric === "actualCost" || metric === "costPerItem" || metric === "costPerUnit") {
    return formatCurrency(value);
  }

  if (metric === "quantityPerItem") {
    return formatDecimal(value, 2);
  }

  return formatNumber(value);
}

function getChangeTone(value: number | null): string {
  if (value === null) return "text-gray-500";
  if (value > 0) return "text-emerald-600";
  if (value < 0) return "text-red-600";
  return "text-gray-700";
}

function calculatePercentChange(current: number, previous: number | null): number | null {
  if (previous === null || previous === 0) return null;
  return ((current - previous) / previous) * 100;
}

function calculateDiffPercent(local: number, national: number): number | null {
  if (national === 0) return null;
  return ((local - national) / national) * 100;
}

function calculateShare(local: number, national: number): number | null {
  if (!national || national === 0) return null;
  return (local / national) * 100;
}

function mapRows(rows: TrendRow[]): DerivedRow[] {
  return rows.map((r) => {
    const actualCost = Number(r.actual_cost);
    const items = Number(r.items);
    const totalQuantity = Number(r.total_quantity);
    const month = r.snapshot_month.slice(0, 7);

    return {
      month,
      monthLabel: formatMonthLabel(month),
      actualCost,
      items,
      totalQuantity,
      costPerItem: safeDivide(actualCost, items),
      quantityPerItem: safeDivide(totalQuantity, items),
      costPerUnit: safeDivide(actualCost, totalQuantity),
    };
  });
}

function buildCombinedChartData(
  localRows: DerivedRow[],
  nationalRows: DerivedRow[]
): CombinedChartRow[] {
  const monthMap = new Map<string, CombinedChartRow>();

  const ensureMonth = (row: DerivedRow) => {
    if (!monthMap.has(row.month)) {
      monthMap.set(row.month, {
        month: row.month,
        monthLabel: row.monthLabel,
        localActualCost: null,
        nationalActualCost: null,
        localItems: null,
        nationalItems: null,
        localTotalQuantity: null,
        nationalTotalQuantity: null,
        localCostPerItem: null,
        nationalCostPerItem: null,
        localQuantityPerItem: null,
        nationalQuantityPerItem: null,
        localCostPerUnit: null,
        nationalCostPerUnit: null,
      });
    }
    return monthMap.get(row.month)!;
  };

  for (const row of localRows) {
    const entry = ensureMonth(row);
    entry.localActualCost = row.actualCost;
    entry.localItems = row.items;
    entry.localTotalQuantity = row.totalQuantity;
    entry.localCostPerItem = row.costPerItem;
    entry.localQuantityPerItem = row.quantityPerItem;
    entry.localCostPerUnit = row.costPerUnit;
  }

  for (const row of nationalRows) {
    const entry = ensureMonth(row);
    entry.nationalActualCost = row.actualCost;
    entry.nationalItems = row.items;
    entry.nationalTotalQuantity = row.totalQuantity;
    entry.nationalCostPerItem = row.costPerItem;
    entry.nationalQuantityPerItem = row.quantityPerItem;
    entry.nationalCostPerUnit = row.costPerUnit;
  }

  return Array.from(monthMap.values()).sort((a, b) => a.month.localeCompare(b.month));
}

function getMetricKeys(metric: Metric): {
  localKey: keyof CombinedChartRow;
  nationalKey: keyof CombinedChartRow;
} {
  switch (metric) {
    case "actualCost":
      return { localKey: "localActualCost", nationalKey: "nationalActualCost" };
    case "items":
      return { localKey: "localItems", nationalKey: "nationalItems" };
    case "totalQuantity":
      return { localKey: "localTotalQuantity", nationalKey: "nationalTotalQuantity" };
    case "costPerItem":
      return { localKey: "localCostPerItem", nationalKey: "nationalCostPerItem" };
    case "quantityPerItem":
      return { localKey: "localQuantityPerItem", nationalKey: "nationalQuantityPerItem" };
    case "costPerUnit":
      return { localKey: "localCostPerUnit", nationalKey: "nationalCostPerUnit" };
    default:
      return { localKey: "localActualCost", nationalKey: "nationalActualCost" };
  }
}

function getMetricValue(row: DerivedRow, metric: Metric): number {
  return row[metric];
}

export default function EpdTrendPage() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();

  const postcode = searchParams.get("postcode") || "B43";
  const bnfPrefix = searchParams.get("bnf_code_prefix") || "";
  const bnfPresentationCode = searchParams.get("bnf_presentation_code") || "";
  const drugNameFromUrl = searchParams.get("drug_name") || "";

  const [draftPostcode, setDraftPostcode] = useState(postcode);
  const [draftBnfPrefix, setDraftBnfPrefix] = useState(bnfPrefix);
  const [draftProductQuery, setDraftProductQuery] = useState("");
  const [selectedProduct, setSelectedProduct] = useState<ProductSearchResult | null>(null);

  const [productResults, setProductResults] = useState<ProductSearchResult[]>([]);
  const [productLoading, setProductLoading] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(false);

  const [localRows, setLocalRows] = useState<TrendRow[]>([]);
  const [nationalRows, setNationalRows] = useState<TrendRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [metric, setMetric] = useState<Metric>("actualCost");

  useEffect(() => {
    setDraftPostcode(postcode);
    setDraftBnfPrefix(bnfPrefix);
  
    if (drugNameFromUrl) {
      setDraftProductQuery(drugNameFromUrl);
    } else if (!bnfPresentationCode) {
      setDraftProductQuery("");
    }
  
    if (!bnfPresentationCode) {
      setSelectedProduct(null);
    }
  }, [postcode, bnfPrefix, bnfPresentationCode, drugNameFromUrl]);

  useEffect(() => {
    if (!bnfPresentationCode) return;

    let cancelled = false;

    async function prefillSelectedProduct() {
      try {
        const res = await fetch(
          `/api/epd/product-search?q=${encodeURIComponent(bnfPresentationCode)}&limit=20`,
          { cache: "no-store" }
        );

        if (!res.ok) {
          return;
        }

        const data: ProductSearchResponse = await res.json();
        const match = Array.isArray(data.results)
          ? data.results.find(
              (item) => item.bnf_presentation_code === bnfPresentationCode
            )
          : null;

        if (!cancelled && match) {
          setSelectedProduct(match);
          setDraftProductQuery(match.bnf_presentation_name);
        }
      } catch {
        // leave silently if prefill lookup fails
      }
    }

    prefillSelectedProduct();

    return () => {
      cancelled = true;
    };
  }, [bnfPresentationCode]);

  useEffect(() => {
    const query = draftProductQuery.trim();

    if (query.length < 3 || selectedProduct?.bnf_presentation_name === query) {
      setProductResults([]);
      return;
    }

    let cancelled = false;

    async function searchProductsApi() {
      setProductLoading(true);

      try {
        const res = await fetch(
          `/api/epd/product-search?q=${encodeURIComponent(query)}&limit=8`,
          { cache: "no-store" }
        );

        if (!res.ok) {
          throw new Error("Failed to search products.");
        }

        const data: ProductSearchResponse = await res.json();

        if (!cancelled) {
          setProductResults(Array.isArray(data.results) ? data.results : []);
        }
      } catch {
        if (!cancelled) {
          setProductResults([]);
        }
      } finally {
        if (!cancelled) {
          setProductLoading(false);
        }
      }
    }

    const timeout = window.setTimeout(searchProductsApi, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timeout);
    };
  }, [draftProductQuery, selectedProduct]);

  useEffect(() => {
    if (!bnfPrefix && !bnfPresentationCode) {
      setLocalRows([]);
      setNationalRows([]);
      setLoading(false);
      return;
    }

    let cancelled = false;

    async function fetchTrend() {
      setLoading(true);
      setError(null);

      try {
        const params = new URLSearchParams();
        params.set("postcode", postcode);

        if (bnfPresentationCode) {
          params.set("bnf_presentation_code", bnfPresentationCode);
        } else if (bnfPrefix) {
          params.set("bnf_code_prefix", bnfPrefix);
        }

        const res = await fetch(`/api/epd/product-trend?${params.toString()}`, {
          cache: "no-store",
        });

        if (!res.ok) {
          throw new Error(`Failed to load trend (${res.status})`);
        }

        const data: TrendResponse = await res.json();

        if (!cancelled) {
          setLocalRows(Array.isArray(data.local) ? data.local : []);
          setNationalRows(Array.isArray(data.national) ? data.national : []);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load trend.");
          setLocalRows([]);
          setNationalRows([]);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    fetchTrend();

    return () => {
      cancelled = true;
    };
  }, [postcode, bnfPrefix, bnfPresentationCode]);

  function applyFilters() {
    const nextParams = new URLSearchParams(searchParams.toString());
    const cleanedPostcode = draftPostcode.trim().toUpperCase();
    const cleanedBnfPrefix = draftBnfPrefix.trim();

    if (cleanedPostcode) {
      nextParams.set("postcode", cleanedPostcode);
    } else {
      nextParams.delete("postcode");
    }

    if (selectedProduct?.bnf_presentation_code) {
      nextParams.set("bnf_presentation_code", selectedProduct.bnf_presentation_code);
      nextParams.delete("bnf_code_prefix");
    } else if (cleanedBnfPrefix) {
      nextParams.set("bnf_code_prefix", cleanedBnfPrefix);
      nextParams.delete("bnf_presentation_code");
    } else {
      nextParams.delete("bnf_presentation_code");
      nextParams.delete("bnf_code_prefix");
    }

    router.push(`${pathname}?${nextParams.toString()}`);
  }

  function resetFilters() {
    setDraftPostcode("B43");
    setDraftBnfPrefix("");
    setDraftProductQuery("");
    setSelectedProduct(null);
    setProductResults([]);
    setShowSuggestions(false);

    const nextParams = new URLSearchParams();
    nextParams.set("postcode", "B43");

    router.push(`${pathname}?${nextParams.toString()}`);
  }

  function handleSelectProduct(product: ProductSearchResult) {
    setSelectedProduct(product);
    setDraftProductQuery(product.bnf_presentation_name);
    setDraftBnfPrefix("");
    setProductResults([]);
    setShowSuggestions(false);
  }

  const localData = useMemo(() => mapRows(localRows), [localRows]);
  const nationalData = useMemo(() => mapRows(nationalRows), [nationalRows]);

  const chartData = useMemo(
    () => buildCombinedChartData(localData, nationalData),
    [localData, nationalData]
  );

  const latestLocalRow = localData[localData.length - 1] ?? null;
  const previousLocalRow = localData.length > 1 ? localData[localData.length - 2] : null;
  const latestNationalRow = nationalData[nationalData.length - 1] ?? null;

  const latestLocalMetricValue = latestLocalRow ? getMetricValue(latestLocalRow, metric) : 0;
  const previousLocalMetricValue = previousLocalRow
    ? getMetricValue(previousLocalRow, metric)
    : null;
  const latestNationalMetricValue = latestNationalRow
    ? getMetricValue(latestNationalRow, metric)
    : 0;

  const localChangeValue =
    previousLocalMetricValue !== null ? latestLocalMetricValue - previousLocalMetricValue : null;

  const localChangePercent = calculatePercentChange(
    latestLocalMetricValue,
    previousLocalMetricValue
  );

  const varianceVsNational = latestNationalRow
    ? calculateDiffPercent(latestLocalMetricValue, latestNationalMetricValue)
    : null;

  const { localKey, nationalKey } = getMetricKeys(metric);

  const summaryCards: SummaryCard[] =
    latestLocalRow && latestNationalRow
      ? [
          {
            label: "Actual cost",
            localValue: formatCurrency(latestLocalRow.actualCost),
            nationalValue: formatCurrency(latestNationalRow.actualCost),
            sharePercent: calculateShare(
              latestLocalRow.actualCost,
              latestNationalRow.actualCost
            ),
          },
          {
            label: "Items",
            localValue: formatNumber(latestLocalRow.items),
            nationalValue: formatNumber(latestNationalRow.items),
            sharePercent: calculateShare(latestLocalRow.items, latestNationalRow.items),
          },
          {
            label: "Total quantity",
            localValue: formatNumber(latestLocalRow.totalQuantity),
            nationalValue: formatNumber(latestNationalRow.totalQuantity),
            sharePercent: calculateShare(
              latestLocalRow.totalQuantity,
              latestNationalRow.totalQuantity
            ),
          },
          {
            label: "Cost per item",
            localValue: formatCurrency(latestLocalRow.costPerItem),
            nationalValue: formatCurrency(latestNationalRow.costPerItem),
            diffPercent: calculateDiffPercent(
              latestLocalRow.costPerItem,
              latestNationalRow.costPerItem
            ),
          },
          {
            label: "Quantity per item",
            localValue: formatDecimal(latestLocalRow.quantityPerItem, 2),
            nationalValue: formatDecimal(latestNationalRow.quantityPerItem, 2),
            diffPercent: calculateDiffPercent(
              latestLocalRow.quantityPerItem,
              latestNationalRow.quantityPerItem
            ),
          },
          {
            label: "Cost per unit",
            localValue: formatCurrency(latestLocalRow.costPerUnit),
            nationalValue: formatCurrency(latestNationalRow.costPerUnit),
            diffPercent: calculateDiffPercent(
              latestLocalRow.costPerUnit,
              latestNationalRow.costPerUnit
            ),
          },
        ]
      : [];

  return (
    <main className="mx-auto max-w-[1280px] space-y-6 p-6">
      <header className="space-y-2">
        <h1 className="text-2xl font-semibold text-gray-900">Prescribing Trends Local & National</h1>
        <p className="text-sm text-gray-600">
          Monthly prescribing trend for the selected product or BNF family in postcode {postcode},
          compared with national.
        </p>
        {bnfPresentationCode ? (
          <div className="text-xs text-gray-500">BNF presentation: {bnfPresentationCode}</div>
        ) : bnfPrefix ? (
          <div className="text-xs text-gray-500">BNF family: {bnfPrefix}</div>
        ) : null}
      </header>

      <section className="rounded-2xl border p-4 shadow-sm">
        <div className="mb-4">
          <h2 className="text-lg font-semibold text-gray-900">Filters</h2>
          <p className="text-sm text-gray-600">
            Search by drug name for an exact product, or enter a BNF family code for a broader trend.
          </p>
        </div>

        <div className="grid gap-4 lg:grid-cols-[180px_minmax(0,1fr)_240px_auto_auto]">
          <div className="space-y-2">
            <label htmlFor="postcode" className="text-sm font-medium text-gray-700">
              Postcode
            </label>
            <input
              id="postcode"
              type="text"
              value={draftPostcode}
              onChange={(e) => setDraftPostcode(e.target.value)}
              placeholder="e.g. NE26"
              className="w-full rounded-xl border px-3 py-2 text-sm"
            />
          </div>

          <div className="relative space-y-2">
            <label htmlFor="productSearch" className="text-sm font-medium text-gray-700">
              Drug name
            </label>
            <input
              id="productSearch"
              type="text"
              value={draftProductQuery}
              onChange={(e) => {
                setDraftProductQuery(e.target.value);
                setSelectedProduct(null);
                setShowSuggestions(true);
              }}
              onFocus={() => setShowSuggestions(true)}
              placeholder="e.g. Aciclovir 200mg tablets 25 tablet"
              className="w-full rounded-xl border px-3 py-2 text-sm"
            />

            {showSuggestions && (productLoading || productResults.length > 0) && (
              <div className="absolute z-20 mt-1 max-h-72 w-full overflow-y-auto rounded-xl border bg-white shadow-lg">
                {productLoading && (
                  <div className="px-3 py-2 text-sm text-gray-500">Searching…</div>
                )}

                {!productLoading &&
                  productResults.map((product) => (
                    <button
                      key={product.bnf_presentation_code}
                      type="button"
                      onClick={() => handleSelectProduct(product)}
                      className="block w-full border-b px-3 py-2 text-left hover:bg-gray-50"
                    >
                      <div className="text-sm font-medium text-gray-900">
                        {product.bnf_presentation_name}
                      </div>
                      <div className="text-xs text-gray-500">
                        {product.bnf_presentation_code} · Family {product.bnf_code_prefix}
                      </div>
                    </button>
                  ))}
              </div>
            )}
          </div>

          <div className="space-y-2">
            <label htmlFor="bnfPrefix" className="text-sm font-medium text-gray-700">
              BNF family code
            </label>
            <input
              id="bnfPrefix"
              type="text"
              value={draftBnfPrefix}
              onChange={(e) => {
                setDraftBnfPrefix(e.target.value);
                if (e.target.value.trim()) {
                  setSelectedProduct(null);
                }
              }}
              placeholder="e.g. 0503021"
              className="w-full rounded-xl border px-3 py-2 text-sm"
            />
          </div>

          <div className="flex items-end">
            <button
              type="button"
              onClick={applyFilters}
              className="rounded-xl border border-gray-900 bg-gray-900 px-4 py-2 text-sm text-white"
            >
              Apply filters
            </button>
          </div>

          <div className="flex items-end">
            <button
              type="button"
              onClick={resetFilters}
              className="rounded-xl border px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
            >
              Reset
            </button>
          </div>
        </div>

        {selectedProduct && (
          <div className="mt-4 rounded-xl border bg-gray-50 px-3 py-2 text-sm text-gray-700">
            Selected product: <span className="font-medium">{selectedProduct.bnf_presentation_name}</span>
          </div>
        )}
      </section>

      {!bnfPrefix && !bnfPresentationCode && (
        <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
          Search for a drug name or enter a BNF family code to view a trend.
        </div>
      )}

      {loading && (
        <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
          Loading trend…
        </div>
      )}

      {!loading && error && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 shadow-sm">
          {error}
        </div>
      )}

      {!loading && !error && localRows.length === 0 && nationalRows.length === 0 && (
        <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
          No trend data found for the current filters.
        </div>
      )}

      {!loading && !error && !latestLocalRow && latestNationalRow && (
        <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
          No local trend data found for this postcode. Showing national trend only.
        </div>
      )}

      {!loading && !error && latestLocalRow && latestNationalRow && (
        <>
          <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {summaryCards.map((card) => (
              <div key={card.label} className="rounded-2xl border p-4 shadow-sm">
                <div className="text-[11px] uppercase tracking-wide text-gray-500">
                  {card.label}
                </div>
                <div className="mt-3 space-y-1">
                  <div className="text-sm text-gray-500">Local</div>
                  <div className="text-lg font-semibold text-gray-900">{card.localValue}</div>
                </div>
                <div className="mt-3 space-y-1">
                  <div className="text-sm text-gray-500">National</div>
                  <div className="text-lg font-semibold text-gray-900">{card.nationalValue}</div>
                </div>

                {card.sharePercent !== undefined ? (
                  <div className="mt-3 text-sm text-gray-600">
                    {card.sharePercent !== null
                      ? `${card.sharePercent.toFixed(2)}% of national`
                      : "—"}
                  </div>
                ) : (
                  <div className={`mt-3 text-sm ${getChangeTone(card.diffPercent ?? null)}`}>
                    {card.diffPercent !== null && card.diffPercent !== undefined
                      ? `${card.diffPercent > 0 ? "+" : ""}${card.diffPercent.toFixed(
                          1
                        )}% vs national`
                      : "—"}
                  </div>
                )}
              </div>
            ))}
          </section>

          <section className="rounded-2xl border p-4 shadow-sm">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div className="space-y-1">
                <h2 className="text-lg font-semibold text-gray-900">Trend chart</h2>
                <p className="text-sm text-gray-600">
                  Compare local and national movement across spend, volume and derived metrics.
                </p>
              </div>

              <div className="flex flex-wrap gap-2">
                {(
                  [
                    "actualCost",
                    "items",
                    "totalQuantity",
                    "costPerItem",
                    "quantityPerItem",
                    "costPerUnit",
                  ] as Metric[]
                ).map((value) => {
                  const active = metric === value;

                  return (
                    <button
                      key={value}
                      type="button"
                      onClick={() => setMetric(value)}
                      className={`rounded-xl border px-3 py-2 text-sm transition ${
                        active
                          ? "border-gray-900 bg-gray-900 text-white"
                          : "border-gray-300 bg-white text-gray-700 hover:bg-gray-50"
                      }`}
                    >
                      {getMetricLabel(value)}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="mt-5 grid gap-4 lg:grid-cols-[1fr_280px]">
              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="monthLabel" />
                    <YAxis
                      tickFormatter={(value: number) => {
                        if (
                          metric === "actualCost" ||
                          metric === "costPerItem" ||
                          metric === "costPerUnit"
                        ) {
                          if (value >= 1000) return `£${Math.round(value / 1000)}k`;
                          return `£${Math.round(value)}`;
                        }

                        if (metric === "quantityPerItem") {
                          return formatDecimal(value, 1);
                        }

                        if (value >= 1000) return `${Math.round(value / 1000)}k`;
                        return `${Math.round(value)}`;
                      }}
                    />
                    <Tooltip
                      formatter={(value: number, name: string) => {
                        const label =
                          name === String(localKey)
                            ? "Local"
                            : name === String(nationalKey)
                            ? "National"
                            : name;
                        return [formatMetricValue(metric, value), label];
                      }}
                    />
                    <Legend />
                    <Line
                      type="monotone"
                      dataKey={String(localKey)}
                      name="Local"
                      strokeWidth={2}
                      dot={{ r: 4 }}
                      connectNulls
                    />
                    <Line
                      type="monotone"
                      dataKey={String(nationalKey)}
                      name="National"
                      strokeWidth={2}
                      dot={{ r: 4 }}
                      strokeDasharray="5 5"
                      connectNulls
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>

              <div className="rounded-2xl border bg-gray-50 p-4">
                <div className="text-[11px] uppercase tracking-wide text-gray-500">
                  Selected metric
                </div>
                <div className="mt-2 text-lg font-semibold text-gray-900">
                  {getMetricLabel(metric)}
                </div>
                <p className="mt-2 text-sm text-gray-600">{getMetricDescription(metric)}</p>

                <div className="mt-5 space-y-4">
                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-gray-500">
                      Local latest
                    </div>
                    <div className="mt-1 text-lg font-semibold text-gray-900">
                      {formatMetricValue(metric, latestLocalMetricValue)}
                    </div>
                  </div>

                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-gray-500">
                      National latest
                    </div>
                    <div className="mt-1 text-lg font-semibold text-gray-900">
                      {formatMetricValue(metric, latestNationalMetricValue)}
                    </div>
                  </div>

                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-gray-500">
                      Local change vs previous month
                    </div>
                    <div className={`mt-1 text-lg font-semibold ${getChangeTone(localChangeValue)}`}>
                      {localChangeValue !== null
                        ? formatMetricValue(metric, localChangeValue)
                        : "—"}
                    </div>
                  </div>

                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-gray-500">
                      Local percentage change
                    </div>
                    <div
                      className={`mt-1 text-lg font-semibold ${getChangeTone(localChangePercent)}`}
                    >
                      {localChangePercent !== null
                        ? `${localChangePercent > 0 ? "+" : ""}${localChangePercent.toFixed(1)}%`
                        : "—"}
                    </div>
                  </div>

                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-gray-500">
                      Variance vs national
                    </div>
                    <div
                      className={`mt-1 text-lg font-semibold ${getChangeTone(
                        varianceVsNational
                      )}`}
                    >
                      {varianceVsNational !== null
                        ? `${varianceVsNational > 0 ? "+" : ""}${varianceVsNational.toFixed(1)}%`
                        : "—"}
                    </div>
                  </div>

                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-gray-500">
                      Latest month
                    </div>
                    <div className="mt-1 text-sm font-medium text-gray-900">
                      {latestLocalRow.monthLabel}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <section className="rounded-2xl border p-4 shadow-sm">
            <div className="mb-4">
              <h2 className="text-lg font-semibold text-gray-900">Monthly comparison</h2>
              <p className="text-sm text-gray-600">
                Local and national monthly values with derived metrics.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-gray-50 text-xs text-gray-600">
                  <tr>
                    <th className="px-4 py-3">Month</th>
                    <th className="px-4 py-3">Local actual cost</th>
                    <th className="px-4 py-3">National actual cost</th>
                    <th className="px-4 py-3">Local items</th>
                    <th className="px-4 py-3">National items</th>
                    <th className="px-4 py-3">Local total qty</th>
                    <th className="px-4 py-3">National total qty</th>
                    <th className="px-4 py-3">Local cost / item</th>
                    <th className="px-4 py-3">National cost / item</th>
                    <th className="px-4 py-3">Local qty / item</th>
                    <th className="px-4 py-3">National qty / item</th>
                    <th className="px-4 py-3">Local cost / unit</th>
                    <th className="px-4 py-3">National cost / unit</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {chartData.map((row, index) => (
                    <tr
                      key={row.month}
                      className={index === chartData.length - 1 ? "bg-amber-50" : ""}
                    >
                      <td className="px-4 py-3 font-medium text-gray-900">{row.monthLabel}</td>
                      <td className="px-4 py-3">
                        {row.localActualCost !== null ? formatCurrency(row.localActualCost) : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.nationalActualCost !== null
                          ? formatCurrency(row.nationalActualCost)
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.localItems !== null ? formatNumber(row.localItems) : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.nationalItems !== null ? formatNumber(row.nationalItems) : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.localTotalQuantity !== null
                          ? formatNumber(row.localTotalQuantity)
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.nationalTotalQuantity !== null
                          ? formatNumber(row.nationalTotalQuantity)
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.localCostPerItem !== null
                          ? formatCurrency(row.localCostPerItem)
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.nationalCostPerItem !== null
                          ? formatCurrency(row.nationalCostPerItem)
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.localQuantityPerItem !== null
                          ? formatDecimal(row.localQuantityPerItem, 2)
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.nationalQuantityPerItem !== null
                          ? formatDecimal(row.nationalQuantityPerItem, 2)
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.localCostPerUnit !== null
                          ? formatCurrency(row.localCostPerUnit)
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {row.nationalCostPerUnit !== null
                          ? formatCurrency(row.nationalCostPerUnit)
                          : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </main>
  );
}