"use client";

import { useMemo, useRef, useState } from "react";
import {
  formatBytes,
  formatDuration,
  formatRelativeDate,
  formatTimestamp,
} from "@/lib/formatters";
import type { TranscriptionResponse } from "@/lib/types";

interface TranscriptViewerProps {
  transcription: TranscriptionResponse | null;
  activePreviewUrl: string | null;
  matchesLocalAudio: boolean;
}

export function TranscriptViewer({
  transcription,
  activePreviewUrl,
  matchesLocalAudio,
}: TranscriptViewerProps) {
  const [viewTab, setViewTab] = useState<"segments" | "full">("segments");
  const [segmentQuery, setSegmentQuery] = useState("");
  const [copied, setCopied] = useState(false);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);

  const filteredSegments = useMemo(() => {
    if (!transcription) return [];
    const q = segmentQuery.trim().toLowerCase();
    if (!q) return transcription.segments;
    return transcription.segments.filter((seg) =>
      seg.text.toLowerCase().includes(q)
    );
  }, [transcription, segmentQuery]);

  if (!transcription) {
    return (
      <section className="flex min-h-[320px] flex-col items-center justify-center rounded-2xl border border-dashed border-slate-800 bg-slate-900/40 p-8 text-center">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-800/80 text-slate-400">
          <svg
            className="h-6 w-6"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <polyline points="14 2 14 8 20 8" />
            <line x1="16" x2="8" y1="13" y2="13" />
            <line x1="16" x2="8" y1="17" y2="17" />
          </svg>
        </div>
        <h3 className="text-sm font-semibold text-slate-200">
          No transcription selected yet
        </h3>
        <p className="mt-1 max-w-md text-xs text-slate-400">
          Record live speech or upload an audio file above, or pick an existing
          transcript from the history panel.
        </p>
      </section>
    );
  }

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(transcription.transcript || "");
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable
    }
  };

  const handleDownload = (format: "txt" | "json") => {
    const content =
      format === "json"
        ? JSON.stringify(transcription, null, 2)
        : transcription.transcript;
    const mime = format === "json" ? "application/json" : "text/plain";
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${transcription.id}.${format}`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const handleSeek = (seconds: number) => {
    if (!audioPlayerRef.current) return;
    audioPlayerRef.current.currentTime = seconds;
    void audioPlayerRef.current.play();
  };

  const meta = transcription.audio_metadata;

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5 shadow-xl shadow-black/30">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-800 pb-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="truncate text-base font-semibold text-slate-100">
              {transcription.filename}
            </h2>
            <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
              {transcription.status}
            </span>
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-400">
            <span className="font-mono text-[11px] text-slate-300">
              {transcription.id}
            </span>
            <span>·</span>
            <span>{formatRelativeDate(transcription.created_at)}</span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleCopy}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-slate-500"
          >
            {copied ? "Copied!" : "Copy Text"}
          </button>
          <button
            type="button"
            onClick={() => handleDownload("txt")}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-slate-500"
          >
            Export .txt
          </button>
          <button
            type="button"
            onClick={() => handleDownload("json")}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-slate-500"
          >
            Export .json
          </button>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] uppercase tracking-wider text-slate-400">
            Language
          </div>
          <div className="mt-1 font-mono text-sm font-semibold text-slate-100">
            {transcription.language || "—"}
            {transcription.language_probability !== null && (
              <span className="ml-1.5 text-xs font-normal text-cyan-400">
                {(transcription.language_probability * 100).toFixed(0)}%
              </span>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] uppercase tracking-wider text-slate-400">
            Duration
          </div>
          <div className="mt-1 font-mono text-sm font-semibold text-slate-100">
            {formatDuration(transcription.duration)}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] uppercase tracking-wider text-slate-400">
            Model
          </div>
          <div className="mt-1 font-mono text-sm font-semibold text-slate-100">
            {transcription.model_size}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] uppercase tracking-wider text-slate-400">
            Inference Time
          </div>
          <div className="mt-1 font-mono text-sm font-semibold text-slate-100">
            {transcription.processing_time_seconds !== null
              ? `${transcription.processing_time_seconds.toFixed(2)}s`
              : "—"}
          </div>
        </div>
      </div>

      {matchesLocalAudio && activePreviewUrl && (
        <div className="mt-4 rounded-xl border border-slate-800 bg-slate-950/70 p-3">
          <div className="mb-1.5 flex items-center justify-between text-[11px] text-slate-400">
            <span>Session Audio Player</span>
            <span>Click any timestamp below to jump</span>
          </div>
          <audio
            ref={audioPlayerRef}
            controls
            src={activePreviewUrl}
            className="h-9 w-full accent-cyan-400"
          />
        </div>
      )}

      {/* View Switcher & Search */}
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-xl border border-slate-800 bg-slate-950 p-1">
          <button
            type="button"
            onClick={() => setViewTab("segments")}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              viewTab === "segments"
                ? "bg-slate-800 text-slate-100"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Timestamped Segments ({transcription.segments.length})
          </button>
          <button
            type="button"
            onClick={() => setViewTab("full")}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              viewTab === "full"
                ? "bg-slate-800 text-slate-100"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Full Transcript
          </button>
        </div>

        {viewTab === "segments" && transcription.segments.length > 0 && (
          <input
            type="search"
            value={segmentQuery}
            onChange={(e) => setSegmentQuery(e.target.value)}
            placeholder="Filter segments..."
            className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100 outline-none focus:border-cyan-500 sm:w-56"
          />
        )}
      </div>

      {/* Transcript Body */}
      <div className="mt-4">
        {viewTab === "full" ? (
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-sm leading-relaxed text-slate-100 whitespace-pre-wrap">
            {transcription.transcript || (
              <span className="italic text-slate-500">
                No speech detected in audio.
              </span>
            )}
          </div>
        ) : filteredSegments.length === 0 ? (
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-6 text-center text-xs text-slate-400">
            {transcription.segments.length === 0
              ? "No speech segments detected in this recording."
              : "No segments match your filter."}
          </div>
        ) : (
          <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
            {filteredSegments.map((seg, index) => (
              <div
                key={`${seg.start}-${seg.end}-${index}`}
                className="group flex items-start gap-3 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3 transition hover:border-slate-700"
              >
                <button
                  type="button"
                  disabled={!matchesLocalAudio || !activePreviewUrl}
                  onClick={() => handleSeek(seg.start)}
                  title={
                    matchesLocalAudio
                      ? `Play from ${formatTimestamp(seg.start)}`
                      : "Audio playback only available for files uploaded/recorded in this session"
                  }
                  className="shrink-0 rounded-md border border-cyan-500/30 bg-cyan-500/10 px-2 py-1 font-mono text-[11px] font-medium text-cyan-300 transition enabled:hover:bg-cyan-500/20 disabled:cursor-default disabled:border-slate-800 disabled:bg-slate-900 disabled:text-slate-400"
                >
                  {formatTimestamp(seg.start)} → {formatTimestamp(seg.end)}
                </button>
                <p className="text-sm leading-relaxed text-slate-100">
                  {seg.text}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Audio Metadata */}
      {meta && (
        <div className="mt-5 rounded-xl border border-slate-800/80 bg-slate-950/50 p-4">
          <div className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Source Audio Metadata
          </div>
          <dl className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3 md:grid-cols-6">
            <div>
              <dt className="text-slate-500">Format</dt>
              <dd className="mt-0.5 font-mono text-slate-200">
                {meta.format_name || "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Codec</dt>
              <dd className="mt-0.5 font-mono text-slate-200">
                {meta.codec || "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Sample Rate</dt>
              <dd className="mt-0.5 font-mono text-slate-200">
                {meta.sample_rate ? `${meta.sample_rate} Hz` : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Channels</dt>
              <dd className="mt-0.5 font-mono text-slate-200">
                {meta.channels ?? "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Bit Rate</dt>
              <dd className="mt-0.5 font-mono text-slate-200">
                {meta.bit_rate
                  ? `${Math.round(meta.bit_rate / 1000)} kbps`
                  : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">File Size</dt>
              <dd className="mt-0.5 font-mono text-slate-200">
                {formatBytes(meta.file_size_bytes)}
              </dd>
            </div>
          </dl>
        </div>
      )}
    </section>
  );
}
