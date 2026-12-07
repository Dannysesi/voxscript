"use client";

import type { HealthResponse } from "@/lib/types";
import { getApiBaseUrl } from "@/lib/api";

interface HeaderBarProps {
  health: HealthResponse | null;
  healthError: string | null;
  checkingHealth: boolean;
  onRefreshHealth: () => void;
}

export function HeaderBar({
  health,
  healthError,
  checkingHealth,
  onRefreshHealth,
}: HeaderBarProps) {
  return (
    <header className="border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 via-sky-500 to-indigo-600 text-slate-950 shadow-lg shadow-cyan-500/20">
            <svg
              className="h-5 w-5"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
              <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
              <line x1="12" x2="12" y1="19" y2="22" />
            </svg>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-semibold tracking-tight text-slate-50">
                VoxScript
              </h1>
              <span className="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 text-[11px] font-medium text-cyan-300">
                Phase 1 Studio
              </span>
            </div>
            <p className="text-xs text-slate-400">
              AI-Powered Audio Intelligence &amp; Whisper Transcription
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden text-right text-xs text-slate-400 md:block">
            <div>API Target</div>
            <div className="font-mono text-[11px] text-slate-300">
              {getApiBaseUrl()}
            </div>
          </div>

          <button
            type="button"
            onClick={onRefreshHealth}
            disabled={checkingHealth}
            title="Click to re-check backend health"
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition ${
              health
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20"
                : "border-rose-500/30 bg-rose-500/10 text-rose-300 hover:bg-rose-500/20"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                checkingHealth
                  ? "animate-pulse bg-amber-400"
                  : health
                    ? "bg-emerald-400"
                    : "bg-rose-400"
              }`}
            />
            {health ? (
              <span>
                Online · {health.default_model}
                {health.model_preloaded ? " (ready)" : " (lazy)"}
              </span>
            ) : (
              <span>{healthError ? "Backend offline" : "Checking API..."}</span>
            )}
          </button>
        </div>
      </div>
    </header>
  );
}
