"use client";

import { useMemo, useState } from "react";
import { formatDuration, formatRelativeDate } from "@/lib/formatters";
import type { TranscriptionResponse } from "@/lib/types";

interface HistorySidebarProps {
  items: TranscriptionResponse[];
  total: number;
  selectedId: string | null;
  loading: boolean;
  onSelect: (item: TranscriptionResponse) => void;
  onRefresh: () => void;
}

export function HistorySidebar({
  items,
  total,
  selectedId,
  loading,
  onSelect,
  onRefresh,
}: HistorySidebarProps) {
  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (item) =>
        item.filename.toLowerCase().includes(q) ||
        item.transcript.toLowerCase().includes(q) ||
        (item.language || "").toLowerCase().includes(q)
    );
  }, [items, search]);

  return (
    <aside className="flex flex-col rounded-2xl border border-slate-800 bg-slate-900/75 p-4 shadow-xl shadow-black/30 lg:sticky lg:top-6 lg:max-h-[calc(100vh-3rem)]">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">
            Transcription History
          </h2>
          <p className="text-[11px] text-slate-400">
            {total} stored {total === 1 ? "recording" : "recordings"}
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-slate-300 transition hover:border-slate-500 disabled:opacity-50"
        >
          {loading ? "..." : "Refresh"}
        </button>
      </div>

      <input
        type="search"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Search transcripts or filenames..."
        className="mb-3 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 outline-none focus:border-cyan-500"
      />

      <div className="flex-1 space-y-2 overflow-y-auto pr-1">
        {filtered.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-800 p-6 text-center text-xs text-slate-500">
            {items.length === 0
              ? "Transcriptions you run will appear here."
              : "No matching history entries."}
          </div>
        ) : (
          filtered.map((item) => {
            const isActive = item.id === selectedId;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelect(item)}
                className={`w-full rounded-xl border p-3 text-left transition ${
                  isActive
                    ? "border-cyan-500/60 bg-cyan-500/10"
                    : "border-slate-800 bg-slate-950/60 hover:border-slate-700 hover:bg-slate-950"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-xs font-semibold text-slate-100">
                    {item.filename}
                  </span>
                  <span className="shrink-0 rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
                    {item.model_size}
                  </span>
                </div>
                <p className="mt-1 line-clamp-2 text-xs text-slate-400">
                  {item.transcript || "No speech detected."}
                </p>
                <div className="mt-2 flex items-center justify-between text-[10px] text-slate-500">
                  <span>
                    {item.language ? item.language.toUpperCase() : "—"} ·{" "}
                    {formatDuration(item.duration)}
                  </span>
                  <span>{formatRelativeDate(item.created_at)}</span>
                </div>
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
}
