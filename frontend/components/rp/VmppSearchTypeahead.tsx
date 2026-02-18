"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";

type Option = { vppid: string; label: string };

export default function VmppSearchTypeahead({
  run,
}: {
  run: (vppid: string) => void;
}) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<Option[]>([]);
  const [activeIndex, setActiveIndex] = useState(-1);

  const rootRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const trimmed = query.trim();
  const listId = useMemo(
    () => `vmpp-typeahead-${Math.random().toString(36).slice(2)}`,
    []
  );

  // --- Debounced fetch (250ms)
  useEffect(() => {
    if (!trimmed) {
      abortRef.current?.abort();
      setResults([]);
      setLoading(false);
      setError(null);
      setActiveIndex(-1);
      setOpen(false);
      return;
    }

    setOpen(true);
    setError(null);

    const handle = window.setTimeout(async () => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setLoading(true);

      try {
        const url = `/api/rp/vmpp/options?limit=20&q=${encodeURIComponent(
          trimmed
        )}`;
        const res = await fetch(url, {
          signal: controller.signal,
          cache: "no-store",
        });

        if (!res.ok) throw new Error(`Failed to search (${res.status})`);

        const data = (await res.json()) as Option[];
        const safe = Array.isArray(data) ? data : [];

        setResults(safe);
        setActiveIndex(safe.length ? 0 : -1);
      } catch (e: any) {
        if (e?.name === "AbortError") return;
        setResults([]);
        setActiveIndex(-1);
        setError(e?.message ?? "Search failed");
      } finally {
        setLoading(false);
      }
    }, 250);

    return () => window.clearTimeout(handle);
  }, [trimmed]);

  // --- click outside closes list
  useEffect(() => {
    const onDown = (evt: MouseEvent) => {
      const el = rootRef.current;
      if (!el) return;
      if (!el.contains(evt.target as Node)) {
        setOpen(false);
        setActiveIndex(-1);
      }
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, []);

  const hasResults = results.length > 0;

  const selectOption = (opt: Option) => {
    setQuery(opt.label);
    setOpen(false);
    setActiveIndex(-1);
    run(opt.vppid);
  };

  // --- Keyboard nav: ↑/↓/Enter/Esc
  const onKeyDown: React.KeyboardEventHandler<HTMLInputElement> = (e) => {
    if (!open && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      setOpen(true);
      return;
    }

    switch (e.key) {
      case "ArrowDown": {
        e.preventDefault();
        if (!hasResults) return;
        setActiveIndex((i) => (i + 1) % results.length);
        break;
      }
      case "ArrowUp": {
        e.preventDefault();
        if (!hasResults) return;
        setActiveIndex((i) => (i - 1 + results.length) % results.length);
        break;
      }
      case "Enter": {
        if (!open) return;
        e.preventDefault();
        if (activeIndex >= 0 && activeIndex < results.length) {
          selectOption(results[activeIndex]);
        }
        break;
      }
      case "Escape": {
        e.preventDefault();
        setOpen(false);
        setActiveIndex(-1);
        break;
      }
    }
  };

  return (
    <div ref={rootRef} className="rounded-2xl border p-4 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        {/* ✅ relative so the dropdown can be absolute-positioned */}
        <div className="flex-1 relative">
          <label className="block text-sm font-medium text-gray-700">
            Drug Tariff listing
          </label>

          <input
            ref={inputRef}
            className="mt-1 w-full rounded-xl border px-3 py-2 text-sm focus:outline-none focus:ring"
            value={query}
            placeholder="Start typing (e.g. aciclovir)…"
            onChange={(e) => setQuery(e.target.value)}
            onFocus={() => {
              if (trimmed) setOpen(true);
            }}
            onKeyDown={onKeyDown}
            aria-autocomplete="list"
            aria-expanded={open}
            aria-controls={listId}
          />

          <p className="mt-1 text-xs text-gray-500">
            Type to search Drug Tariff listings (max 20 results).
          </p>

          {/* ✅ Dropdown overlay */}
          {open && (
            <div
              id={listId}
              role="listbox"
              className="absolute z-50 mt-2 w-full overflow-hidden rounded-xl border bg-white shadow-lg"
            >
              {loading && (
                <div className="px-3 py-2 text-sm text-gray-600">Loading…</div>
              )}

              {!loading && error && (
                <div className="px-3 py-2 text-sm text-red-600">{error}</div>
              )}

              {!loading && !error && trimmed && results.length === 0 && (
                <div className="px-3 py-2 text-sm text-gray-600">No results</div>
              )}

              {!loading && !error && results.length > 0 && (
                <ul className="max-h-72 overflow-auto list-none m-0 p-0">
                  {results.map((opt, idx) => {
                    const active = idx === activeIndex;
                    return (
                      <li
                        key={opt.vppid}
                        role="option"
                        aria-selected={active}
                        className={[
                          "cursor-pointer px-3 py-2 text-sm",
                          "whitespace-nowrap overflow-hidden text-ellipsis",
                          active ? "bg-gray-100" : "bg-white",
                        ].join(" ")}
                        onMouseEnter={() => setActiveIndex(idx)}
                        onMouseDown={(e) => {
                          e.preventDefault();
                          selectOption(opt);
                        }}
                        title={opt.label}
                      >
                        {opt.label}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          )}
        </div>

        <button
          className="relative -top-[20px] h-10 rounded-xl bg-black px-6 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
          onClick={() => {
            if (activeIndex >= 0 && activeIndex < results.length) {
              selectOption(results[activeIndex]);
            }
          }}
          disabled={!open || !hasResults || !!error}
          title="Select highlighted result"
        >
          Show Top 5
        </button>
      </div>
    </div>
  );
}


