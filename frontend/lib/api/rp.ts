import type { Top5Response, DtHistoryResponse } from "@/lib/types/rp";
import type { Top30Response } from "@/lib/types/rp";
import type { DtSeriesResponse } from "@/lib/types/rp";
/* =========================
   Top 5
========================= */

export type FetchTop5Result =
  | { ok: true; data: Top5Response }
  | { ok: false; status: number; message: string };

export async function fetchTop5ByVmpp(vppid: string): Promise<FetchTop5Result> {
  const url = `/api/rp/vmpp/${encodeURIComponent(vppid)}/top5`;

  try {
    const res = await fetch(url, { cache: "no-store" });

    if (!res.ok) {
      const text = await res.text().catch(() => "");
      console.error("Top5 HTTP error", {
        url,
        status: res.status,
        body: text,
      });

      return {
        ok: false as const,
        status: res.status,
        message: text || `Request failed (${res.status})`,
      };
    }

    const data = (await res.json()) as Top5Response;
    return { ok: true as const, data };

  } catch (err) {
    console.error("Top5 network error", {
      url,
      error: err,
    });

    return {
      ok: false as const,
      status: 0,
      message: err instanceof Error ? err.message : "Network error",
    };
  }
}

/* =========================
   DT History
========================= */

export type FetchDtHistoryResult =
  | { ok: true; data: DtHistoryResponse }
  | { ok: false; status: number; message: string };

export async function fetchDtHistoryByVmpp(
  vppid: string,
  months = 12
): Promise<FetchDtHistoryResult> {
  const url = `/api/rp/vmpp/${encodeURIComponent(vppid)}/dt-history?months=${months}`;

  try {
    const res = await fetch(url, { cache: "no-store" });

    if (!res.ok) {
      const text = await res.text().catch(() => "");
      console.error("DT history HTTP error", {
        url,
        status: res.status,
        body: text,
      });

      return {
        ok: false as const,
        status: res.status,
        message: text || `Request failed (${res.status})`,
      };
    }

    const data = (await res.json()) as DtHistoryResponse;
    return { ok: true as const, data };

  } catch (err) {
    console.error("DT history network error", {
      url,
      error: err,
    });

    return {
      ok: false as const,
      status: 0,
      message: err instanceof Error ? err.message : "Network error",
    };
  }
}


/* =========================
   top 30
========================= */


export type FetchTop30Result =
  | { ok: true; data: Top30Response }
  | { ok: false; status: number; message: string };

export async function fetchTop30(limit = 30): Promise<FetchTop30Result> {
  const url = `/api/rp/top30?limit=${encodeURIComponent(String(limit))}`;

  try {
    const res = await fetch(url, { cache: "no-store" });

    if (!res.ok) {
      const text = await res.text().catch(() => "");
      return { ok: false as const, status: res.status, message: text || `Request failed (${res.status})` };
    }

    const data = (await res.json()) as Top30Response;
    return { ok: true as const, data };
  } catch (err) {
    return { ok: false as const, status: 0, message: err instanceof Error ? err.message : "Network error" };
  }
}

import type { ConcessionsResponse } from "@/lib/types/rp";

export async function fetchConcessions(
  month?: string,
  limit: number = 50,
  offset: number = 0
): Promise<ConcessionsResponse> {
  const params = new URLSearchParams();
  if (month) params.set("month", month);
  params.set("limit", String(limit));
  params.set("offset", String(offset));

  const res = await fetch(`/api/rp/concessions?${params.toString()}`, {
    cache: "no-store",
  });

  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`Failed to fetch concessions (${res.status}) ${text}`);
  }

  return res.json();
}


/* =========================
   DT Insights
========================= */


export async function fetchDtSeriesByVmpp(vppid: string, months = 25) {
  const res = await fetch(`/api/rp/vmpp/${vppid}/dt-series?months=${months}`);
  if (!res.ok) {
    return { ok: false as const, status: res.status, message: `HTTP ${res.status}` };
  }
  const data = (await res.json()) as DtSeriesResponse;
  return { ok: true as const, status: res.status, data };
}

/* =========================
   search EPD product
========================= */

export async function searchEpdProduct(query: string) {
  const res = await fetch(
    `/api/epd/product-search?q=${encodeURIComponent(query)}&limit=1`
  );

  if (!res.ok) return null;

  const data = await res.json();

  if (!data.results || data.results.length === 0) return null;

  return data.results[0];
}