"use client";

import { useState } from "react";
import ConcessionsTable from "@/components/rp/ConcessionsTable";

type Props = {
  month?: string;
};

export default function ConcessionsModal({ month }: Props) {
  const [open, setOpen] = useState(false);

  return (
    <>
      {/* Trigger Button */}
      <button
        onClick={() => setOpen(true)}
        className="rounded-lg border px-4 py-2 text-sm font-medium hover:bg-muted transition"
      >
        View concessions
      </button>

      {/* Modal */}
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          {/* Overlay */}
          <div
            className="absolute inset-0 bg-black/40"
            onClick={() => setOpen(false)}
          />

          {/* Modal panel */}
          <div className="relative z-10 w-full max-w-5xl rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold">Concessions</h2>
              <button
                onClick={() => setOpen(false)}
                className="text-sm text-muted-foreground hover:text-black"
              >
                Close
              </button>
            </div>

            <div className="max-h-[75vh] overflow-y-auto">
              <ConcessionsTable month={month} />
            </div>
          </div>
        </div>
      )}
    </>
  );
}

