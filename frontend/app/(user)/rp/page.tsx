"use client";

import { useEffect, useRef, useState } from "react";
import { fetchTop5ByVmpp } from "@/lib/api/rp";
import { Top5Response } from "@/lib/types/rp";
import VmppSearchTypeahead from "@/components/rp/VmppSearchTypeahead";
import { Top5Table } from "@/components/rp/Top5Table";
import { LoadingState, ErrorState, EmptyState } from "@/components/rp/States";
import { ShoppingList, type ListItem } from "@/components/rp/ShoppingList";
import { ShoppingListSummary } from "@/components/rp/ShoppingListSummary";
import { fetchTop30 } from "@/lib/api/rp";
import type { Top30Response } from "@/lib/types/rp";
import Top30Table from "@/components/rp/Top30Table";
import { Modal } from "@/components/rp/ShoppingModal";
import type { FetchTop5Result } from "@/lib/api/rp";
//import DtPriceChart from "@/components/rp/DtPriceChart";
import ConcessionsModal from "@/components/rp/ConcessionsModal";
import DtInsightsPanel from "@/components/rp/DtInsightsPanel";



function isErr(r: FetchTop5Result): r is Extract<FetchTop5Result, { ok: false }> {
  return r.ok === false;
}

type UiState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "empty" }
  | { status: "success"; data: Top5Response };

  function isListItemArray(value: unknown): value is ListItem[] {
    if (!Array.isArray(value)) return false;
  
    return value.every((x) => {
      if (!x || typeof x !== "object") return false;
      const o = x as any;
  
      return (
        typeof o.key === "string" &&
        typeof o.vppid === "string" &&
        (typeof o.listingName === "string" || o.listingName === null) &&
        typeof o.appid === "string" &&
        (typeof o.gtin === "string" || o.gtin === null) &&
        (typeof o.supplier === "string" || o.supplier === null) &&
        typeof o.productName === "string" &&
        typeof o.qty === "number" &&
        typeof o.reimbursementPerPackPence === "number" &&
        typeof o.purchasePerPackPence === "number" &&
        typeof o.residualPerPackPence === "number"
      );
    });
  }

export default function RpDashboardPage() {
  
  const [ui, setUi] = useState<UiState>({ status: "idle" });
  const [list, setList] = useState<ListItem[]>([]);
  const hasLoadedList = useRef(false);
  const [openList, setOpenList] = useState(false);

  async function run(vppid: string) {
    setUi({ status: "loading" });

    const result = await fetchTop5ByVmpp(vppid);
    console.log("Top5 result", { vppid, result });

    if (isErr(result)) {
      setUi({ status: "error", message: result.message });
      return;
    }

    if (!result.data.top5 || result.data.top5.length === 0) {
      setUi({ status: "empty" });
      return;
    }

    setUi({ status: "success", data: result.data });
  }

  function addToList(row: Top5Response["top5"][number], qty: number) {
    if (ui.status !== "success") return;
  
    const listing = ui.data.listing;
  
    const reimbursement =
      listing.dt_effective_price_pence ?? listing.dt_price_pence ?? 0;
  
    const purchase = row.purchase_price_pence ?? 0;
    const residual = row.residual_profit_per_pack_pence ?? 0;
  
    const key = `${listing.vppid}-${row.appid}`;
    const q = Math.max(1, Math.floor(qty));
  
    setList((prev) => {
      const existing = prev.find((x) => x.key === key);
  
      if (!existing) {
        return [
          ...prev,
          {
            key,
            vppid: listing.vppid,
            listingName: listing.name,
            appid: row.appid,
            gtin: row.gtin ?? null,
            supplier: row.supplier ?? null,
            productName: row.product_name,
            qty: q,
            reimbursementPerPackPence: reimbursement,
            purchasePerPackPence: purchase,
            residualPerPackPence: residual,
          },
        ];
      }
  
      return prev.map((x) =>
        x.key === key ? { ...x, qty: x.qty + q } : x
      );
    });
  }

  function removeFromList(key: string) {
    setList((prev) => prev.filter((x) => x.key !== key));
  }
  
  function updateListQty(key: string, qty: number) {
    const q = Math.max(1, Math.floor(qty));
    setList((prev) =>
      prev.map((x) => (x.key === key ? { ...x, qty: q } : x))
    );
  }

  function clearList() {
    setList([]);
  }

  useEffect(() => {
    let initial: ListItem[] | null = null;
  
    const raw = localStorage.getItem("rp-shopping-list");
  
    if (raw) {
      try {
        const parsed = JSON.parse(raw);
        if (isListItemArray(parsed)) {
          initial = parsed;
        } else {
          console.warn("rp-shopping-list failed validation; ignoring.");
        }
      } catch (e) {
        console.warn("Failed to parse rp-shopping-list; ignoring.", e);
      }
    }
  
    // ✅ mark loaded BEFORE setting state (prevents save effect writing [])
    hasLoadedList.current = true;
  
    if (initial) {
      setList(initial);
    }
  }, []);
  
  useEffect(() => {
    if (!hasLoadedList.current) return;
  
    if (list.length === 0) {
      localStorage.removeItem("rp-shopping-list");
      return;
    }
  
    localStorage.setItem("rp-shopping-list", JSON.stringify(list));
  }, [list]);

  const [top30, setTop30] = useState<Top30Response | null>(null);
  const [top30Err, setTop30Err] = useState<string | null>(null);
//top 30 table
  useEffect(() => {
    fetchTop30(30).then((r) => {
      if (r.ok === false) {
        setTop30Err(r.message);
        return;
      }
      setTop30(r.data);
    });
  }, []);

  const [showTop30, setShowTop30] = useState(false);
//collapsable panel effect for top 30 table
useEffect(() => {
  const raw = localStorage.getItem("rp-show-top30");
  if (raw != null) setShowTop30(raw === "1");
}, []);

useEffect(() => {
  localStorage.setItem("rp-show-top30", showTop30 ? "1" : "0");
}, [showTop30]);
  
  
    return (
      <main className="mx-auto max-w-[1600px] p-4 sm:p-6">
  <header className="space-y-2">
    <h1 className="text-2xl font-semibold">Residual Profit Dashboard</h1>
    <p className="text-sm text-gray-600">
      Select a Drug Tariff listing and view the top 5 residual profit products.
    </p>
  </header>

  <div className="mt-6 grid gap-6 lg:grid-cols-12">
    {/* LEFT: 8/12 */}
    {/* top 5 RP compared with DT price */}
    <section className="space-y-6 lg:col-span-8">
  <VmppSearchTypeahead run={run} />

  {ui.status === "loading" && <LoadingState />}
  {ui.status === "error" && <ErrorState message={ui.message} />}
  {ui.status === "empty" && <EmptyState />}
  {ui.status === "success" && (
    <>
      <Top5Table data={ui.data} onAdd={addToList} />
      <DtInsightsPanel vppid={ui.data?.listing?.vppid ?? null} months={25} />
    </>
  )}

  {ui.status === "idle" && (
    <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
      Choose a listing to get started.
    </div>
  )}
{/* top 30 table */}

{top30 && (
  <div className="rounded-2xl border p-4 shadow-sm">
    <div className="flex items-center justify-between gap-3">
      <div>
        <div className="font-medium">Top 30 residual profit items (global)</div>
        <div className="text-xs text-muted-foreground">
          Ranked by residual per pack
        </div>
      </div>

      <div className="flex items-start gap-2">
        <ConcessionsModal/>

        <button
          type="button"
          className="rounded-xl border px-3 py-2 text-sm hover:bg-gray-50"
          onClick={() => setShowTop30((v) => !v)}
        >
          {showTop30 ? "Hide" : "Show"}
        </button>
      </div>
    </div>

    {showTop30 && (
      <div className="mt-4">
        <Top30Table data={top30} />
      </div>
    )}
  </div>
)}

</section>

    {/* RIGHT: 4/12 */}
    {/* Disclaimer */}
    <aside className="space-y-4 lg:col-span-4 lg:sticky lg:top-6 lg:self-start">
      <div className="rounded-2xl border p-4 text-sm text-gray-600 shadow-sm">
        <div className="font-semibold text-gray-800">Pricing note</div>
        <p className="mt-1 text-xs leading-relaxed text-gray-600">
          “Purchase price” values are <strong>NHS indicative prices</strong> and do not include supplier
          discounts, rebates, or volume incentives. Results are directional and intended to
          help prioritise items for review. Actual profitability may differ. Supplier pricing
          integration will be added when available.
        </p>
      </div>
      {/* Shopping list summary */}
      <ShoppingListSummary items={list} onOpen={() => setOpenList(true)} />

      <Modal
        open={openList}
        title="Shopping List (full details)"
        onClose={() => setOpenList(false)}
      >
        <ShoppingList
          items={list}
          onRemove={removeFromList}
          onUpdateQty={updateListQty}
          onClear={clearList}
        />
      </Modal>
    </aside>
  </div>
</main>
    );
    
}
