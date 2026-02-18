"use client";

import { useEffect, useMemo, useState } from "react";
import type { ConcessionItem, ConcessionsResponse } from "@/lib/types/rp";
import { fetchConcessions } from "@/lib/api/rp";
import { LoadingState, ErrorState, EmptyState } from "@/components/rp/States";

function gbpFromPence(pence: number | null | undefined): string {
  if (pence === null || pence === undefined) return "—";
  return (pence / 100).toFixed(2);
}

type Props = {
  month?: string; // "2026-02" optional. If omitted, backend defaults to current month.
};

export default function ConcessionsTable({ month }: Props) {
  const [data, setData] = useState<ConcessionsResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  // pagination
  const [limit] = useState<number>(20);
  const [offset, setOffset] = useState<number>(0);

  // reset paging when month changes
  useEffect(() => {
    setOffset(0);
  }, [month]);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setErr(null);

    fetchConcessions(month, limit, offset)
      .then((d) => {
        if (!alive) return;
        setData(d);
      })
      .catch((e: unknown) => {
        if (!alive) return;
        setErr(e instanceof Error ? e.message : "Unknown error");
      })
      .finally(() => {
        if (!alive) return;
        setLoading(false);
      });

    return () => {
      alive = false;
    };
  }, [month, limit, offset]);

  const rows: ConcessionItem[] = useMemo(() => {
    if (!data?.items) return [];
    // NOTE: once backend sorts by uplift, remove this client sort to preserve paging order
    return [...data.items].sort(
      (a, b) => (b.dt_uplift_pence ?? 0) - (a.dt_uplift_pence ?? 0)
    );
  }, [data]);

  if (loading) return <LoadingState />;
  if (err) return <ErrorState message={err} />;
  if (!data || data.count === 0) return <EmptyState />;

  const start = data.count === 0 ? 0 : Math.min(data.offset + 1, data.count);
  const end = Math.min(data.offset + data.items.length, data.count);

  const canPrev = data.prev_offset !== null && data.prev_offset !== undefined;
  const canNext = data.next_offset !== null && data.next_offset !== undefined;

  return (
    <div className="space-y-3">
      <div className="flex items-baseline justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold">Concessions</h3>
          <p className="text-sm text-muted-foreground">
            Month: <span className="font-mono">{data.month}</span> · {data.count} item(s)
          </p>
          <p className="text-xs text-muted-foreground">
            Showing {start}–{end} of {data.count}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            className="rounded-xl border px-3 py-2 text-sm hover:bg-gray-50 disabled:opacity-50"
            onClick={() => canPrev && setOffset(data.prev_offset as number)}
            disabled={!canPrev}
          >
            Prev
          </button>
          <button
            type="button"
            className="rounded-xl border px-3 py-2 text-sm hover:bg-gray-50 disabled:opacity-50"
            onClick={() => canNext && setOffset(data.next_offset as number)}
            disabled={!canNext}
          >
            Next
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border">
        <table className="min-w-full text-sm">
          <thead className="bg-muted/40">
            <tr className="text-left">
              <th className="px-3 py-2">Product</th>
              <th className="px-3 py-2">VPPID</th>
              <th className="px-3 py-2">Base DT</th>
              <th className="px-3 py-2">Concession</th>
              <th className="px-3 py-2">Uplift</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const upliftGbp = gbpFromPence(r.dt_uplift_pence);
              return (
                <tr key={r.vppid} className="border-t">
                  <td className="px-3 py-2">
                    <div className="font-medium">{r.name ?? "—"}</div>
                    <div className="text-xs text-muted-foreground">
                      {r.dt_uplift_pence > 0 ? (
                        <span className="inline-flex items-center gap-1 rounded-full border px-2 py-0.5">
                          Concession
                        </span>
                      ) : null}
                    </div>
                  </td>
                  <td className="px-3 py-2 font-mono">{r.vppid}</td>
                  <td className="px-3 py-2">£{gbpFromPence(r.dt_base_price_pence)}</td>
                  <td className="px-3 py-2">£{gbpFromPence(r.dt_concession_price_pence)}</td>
                  <td className="px-3 py-2 font-semibold">+£{upliftGbp}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

