"use client";

import React from "react";
import type { Top30Response } from "@/lib/types/rp";

const gbp = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP" });

function fmtPence(pence: number | null | undefined) {
  if (pence == null) return "—";
  return gbp.format(pence / 100);
}

export default function Top30Table({ data }: { data: Top30Response }) {
  return (
    <div className="rounded-2xl border p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <div className="font-medium">Top {data.limit} residual profit items (global)</div>
        <div className="text-xs text-muted-foreground">Ranked by residual per pack</div>
      </div>

      <div className="overflow-auto">
        <table className="min-w-[900px] w-full text-sm">
          <thead className="text-left text-xs text-gray-600">
            <tr className="border-b">
              <th className="py-2 pr-3">Product</th>
              <th className="py-2 pr-3">Supplier</th>
              <th className="py-2 pr-3">DT price</th>
              <th className="py-2 pr-3">Purchase</th>
              <th className="py-2 pr-3">Residual</th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((x) => (
              <tr key={x.appid} className="border-b last:border-0">
                <td className="py-2 pr-3">
                  <div className="font-medium text-gray-900">{x.product_name ?? "—"}</div>
                  <div className="text-xs text-gray-500">
                    {x.listing_name ?? "—"} · VPPID {x.vppid}
                  </div>
                </td>
                <td className="py-2 pr-3">{x.supplier ?? "—"}</td>
                <td className="py-2 pr-3">{fmtPence(x.dt_price_pence)}</td>
                <td className="py-2 pr-3">{fmtPence(x.purchase_price_pence)}</td>
                <td className="py-2 pr-3 font-medium">{fmtPence(x.residual_profit_per_pack_pence)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
