"use client";

import { useEffect, useRef, useState } from "react";
import { formatBytes, formatDuration } from "@/lib/formatters";
import type { WhisperModelSize } from "@/lib/types";
import { BrowserWavRecorder } from "@/lib/wav-recorder";

type InputMode = "record" | "upload";

const ACCEPTED_EXTENSIONS = [".mp3", ".wav", ".m4a", ".flac", ".ogg"];
const MODEL_OPTIONS: { value: WhisperModelSize; label: string; hint: string }[] =
  [
    { value: "tiny", label: "tiny", hint: "Fastest · lowest memory" },
    { value: "base", label: "base (Recommended)", hint: "Balanced MVP default" },
    { value: "small", label: "small", hint: "Higher accuracy · slower CPU" },
    { value: "medium", label: "medium", hint: "High accuracy · heavy CPU" },
    { value: "large-v3", label: "large-v3", hint: "Maximum quality · large" },
  ];

const LANGUAGE_PRESETS = [
  { value: "", label: "Auto-detect language" },
  { value: "en", label: "English (en)" },
  { value: "fr", label: "French (fr)" },
  { value: "es", label: "Spanish (es)" },
  { value: "de", label: "German (de)" },
  { value: "pt", label: "Portuguese (pt)" },
  { value: "yo", label: "Yoruba (yo)" },
  { value: "ha", label: "Hausa (ha)" },
];

interface AudioCapturePanelProps {
  selectedFile: File | null;
  previewUrl: string | null;
  isTranscribing: boolean;
  errorMessage: string | null;
  onFileReady: (file: File | null, previewUrl: string | null) => void;
  onTranscribe: (params: {
    file: File;
    modelSize: WhisperModelSize;
    language: string;
  }) => Promise<void>;
}

export function AudioCapturePanel({
  selectedFile,
  previewUrl,
  isTranscribing,
  errorMessage,
  onFileReady,
  onTranscribe,
}: AudioCapturePanelProps) {
  const [mode, setMode] = useState<InputMode>("record");
  const [modelSize, setModelSize] = useState<WhisperModelSize>("base");
  const [language, setLanguage] = useState<string>("");
  const [customLanguage, setCustomLanguage] = useState<string>("");
  const [isDragging, setIsDragging] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  // Live recording state
  const [isRecording, setIsRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [waveformBars, setWaveformBars] = useState<number[]>(() =>
    Array.from({ length: 28 }, () => 8)
  );
  const [processingElapsed, setProcessingElapsed] = useState(0);

  const recorderRef = useRef<BrowserWavRecorder | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const animFrameRef = useRef<number | null>(null);
  const recordTimerRef = useRef<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!isTranscribing) {
      return;
    }
    const start = performance.now();
    const interval = window.setInterval(() => {
      setProcessingElapsed((performance.now() - start) / 1000);
    }, 100);
    return () => {
      window.clearInterval(interval);
    };
  }, [isTranscribing]);

  useEffect(() => {
    return () => {
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
      if (recordTimerRef.current) window.clearInterval(recordTimerRef.current);
      if (recorderRef.current) {
        void recorderRef.current.cleanup();
      }
    };
  }, []);

  const stopVisualizers = () => {
    if (animFrameRef.current) {
      cancelAnimationFrame(animFrameRef.current);
      animFrameRef.current = null;
    }
    if (recordTimerRef.current) {
      window.clearInterval(recordTimerRef.current);
      recordTimerRef.current = null;
    }
    analyserRef.current = null;
    setWaveformBars(Array.from({ length: 28 }, () => 8));
  };

  const handleStartRecording = async () => {
    setLocalError(null);
    onFileReady(null, null);

    try {
      const recorder = new BrowserWavRecorder();
      const analyser = await recorder.start();
      recorderRef.current = recorder;
      analyserRef.current = analyser;
      setIsRecording(true);
      setRecordingSeconds(0);

      const startedAt = performance.now();
      recordTimerRef.current = window.setInterval(() => {
        setRecordingSeconds((performance.now() - startedAt) / 1000);
      }, 100);

      const freqData = new Uint8Array(analyser.frequencyBinCount);
      const updateBars = () => {
        if (!analyserRef.current) return;
        analyserRef.current.getByteFrequencyData(freqData);
        const barCount = 28;
        const step = Math.max(1, Math.floor(freqData.length / barCount));
        const nextBars: number[] = [];
        for (let i = 0; i < barCount; i += 1) {
          const val = freqData[Math.min(freqData.length - 1, i * step)] ?? 0;
          const heightPct = Math.max(8, Math.round((val / 255) * 100));
          nextBars.push(heightPct);
        }
        setWaveformBars(nextBars);
        animFrameRef.current = requestAnimationFrame(updateBars);
      };
      animFrameRef.current = requestAnimationFrame(updateBars);
    } catch (err) {
      stopVisualizers();
      setIsRecording(false);
      setLocalError(
        err instanceof Error
          ? err.message
          : "Unable to access your microphone."
      );
    }
  };

  const handleStopRecording = async () => {
    if (!recorderRef.current) return;
    stopVisualizers();
    setIsRecording(false);

    try {
      const result = await recorderRef.current.stop();
      recorderRef.current = null;
      if (result.durationSeconds < 0.15) {
        setLocalError("Recording was too short. Please record at least 1 second.");
        return;
      }
      const objectUrl = URL.createObjectURL(result.blob);
      onFileReady(result.file, objectUrl);
    } catch (err) {
      setLocalError(
        err instanceof Error ? err.message : "Failed to finalize WAV recording."
      );
    }
  };

  const validateAndSelectFile = (file: File) => {
    setLocalError(null);
    const lowerName = file.name.toLowerCase();
    const hasSupportedExt = ACCEPTED_EXTENSIONS.some((ext) =>
      lowerName.endsWith(ext)
    );
    if (!hasSupportedExt) {
      setLocalError(
        `Unsupported file format. Please choose: ${ACCEPTED_EXTENSIONS.join(", ")}`
      );
      return;
    }
    if (file.size === 0) {
      setLocalError("The selected file is empty (0 bytes).");
      return;
    }
    const objectUrl = URL.createObjectURL(file);
    onFileReady(file, objectUrl);
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      validateAndSelectFile(file);
    }
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selectedFile || isRecording || isTranscribing) return;
    setLocalError(null);
    setProcessingElapsed(0);
    const resolvedLanguage =
      language === "__custom__" ? customLanguage.trim() : language;
    await onTranscribe({
      file: selectedFile,
      modelSize,
      language: resolvedLanguage,
    });
  };

  const activeError = localError || errorMessage;

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5 shadow-xl shadow-black/30">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-100">
            Audio Input Studio
          </h2>
          <p className="text-xs text-slate-400">
            Record directly from your microphone or upload an audio file
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-800 bg-slate-950 p-1">
          <button
            type="button"
            disabled={isRecording || isTranscribing}
            onClick={() => {
              setMode("record");
              setLocalError(null);
            }}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              mode === "record"
                ? "bg-cyan-500 text-slate-950 shadow-sm"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Live Recording
          </button>
          <button
            type="button"
            disabled={isRecording || isTranscribing}
            onClick={() => {
              setMode("upload");
              setLocalError(null);
            }}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              mode === "upload"
                ? "bg-cyan-500 text-slate-950 shadow-sm"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Upload File
          </button>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {mode === "record" ? (
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-5">
            <div className="flex flex-col items-center gap-4 text-center">
              {/* Live Waveform Visualizer */}
              <div
                aria-hidden="true"
                className="flex h-16 w-full max-w-md items-center justify-center gap-1 rounded-lg border border-slate-800/80 bg-slate-900/60 px-4"
              >
                {waveformBars.map((height, idx) => (
                  <div
                    key={idx}
                    style={{ height: `${height}%` }}
                    className={`w-1.5 rounded-full transition-all duration-75 ${
                      isRecording
                        ? "bg-gradient-to-t from-cyan-500 to-rose-400"
                        : "bg-slate-700"
                    }`}
                  />
                ))}
              </div>

              <div className="font-mono text-2xl font-semibold tracking-wider text-slate-100">
                {formatDuration(recordingSeconds)}
              </div>

              <div className="flex flex-wrap items-center justify-center gap-3">
                {!isRecording ? (
                  <button
                    type="button"
                    disabled={isTranscribing}
                    onClick={handleStartRecording}
                    className="inline-flex items-center gap-2 rounded-full bg-rose-500 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-rose-500/25 transition hover:bg-rose-400 disabled:opacity-50"
                  >
                    <span className="h-2.5 w-2.5 rounded-full bg-white" />
                    {selectedFile ? "Record Again" : "Start Recording"}
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={handleStopRecording}
                    className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-5 py-2.5 text-sm font-semibold text-slate-950 shadow-lg transition hover:bg-white"
                  >
                    <span className="h-2.5 w-2.5 rounded-sm bg-rose-600" />
                    Stop Recording
                  </button>
                )}
              </div>

              <p className="text-xs text-slate-400">
                {isRecording
                  ? "Recording live PCM audio — speak clearly into your microphone."
                  : "Captures uncompressed 16-bit WAV audio directly in your browser."}
              </p>
            </div>
          </div>
        ) : (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            className={`cursor-pointer rounded-xl border-2 border-dashed p-7 text-center transition ${
              isDragging
                ? "border-cyan-400 bg-cyan-500/10"
                : "border-slate-700 bg-slate-950/60 hover:border-slate-500"
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept={ACCEPTED_EXTENSIONS.join(",")}
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) validateAndSelectFile(file);
              }}
            />
            <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-slate-800 text-cyan-400">
              <svg
                className="h-5 w-5"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                <polyline points="17 8 12 3 7 8" />
                <line x1="12" x2="12" y1="3" y2="15" />
              </svg>
            </div>
            <p className="text-sm font-medium text-slate-200">
              Drop an audio file here, or{" "}
              <span className="text-cyan-400 underline">browse</span>
            </p>
            <p className="mt-1 text-xs text-slate-400">
              Supports MP3, WAV, M4A, FLAC, and OGG (max 50 MB default)
            </p>
          </div>
        )}

        {/* Selected / Recorded Audio Preview */}
        {selectedFile && !isRecording && (
          <div className="rounded-xl border border-slate-800 bg-slate-950/80 p-4">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <span className="inline-flex h-2 w-2 shrink-0 rounded-full bg-cyan-400" />
                <span className="truncate text-sm font-medium text-slate-100">
                  {selectedFile.name}
                </span>
                <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                  {formatBytes(selectedFile.size)}
                </span>
              </div>
              <button
                type="button"
                disabled={isTranscribing}
                onClick={() => onFileReady(null, null)}
                className="text-xs text-slate-400 hover:text-rose-400 disabled:opacity-50"
              >
                Clear
              </button>
            </div>
            {previewUrl && (
              <audio
                controls
                src={previewUrl}
                className="mt-2 h-10 w-full accent-cyan-400"
              />
            )}
          </div>
        )}

        {/* Inference Options */}
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="model-size"
              className="mb-1.5 block text-xs font-medium text-slate-300"
            >
              Whisper Model
            </label>
            <select
              id="model-size"
              value={modelSize}
              disabled={isTranscribing}
              onChange={(e) =>
                setModelSize(e.target.value as WhisperModelSize)
              }
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
            >
              {MODEL_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label} — {opt.hint}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="language-select"
              className="mb-1.5 block text-xs font-medium text-slate-300"
            >
              Language
            </label>
            <select
              id="language-select"
              value={language}
              disabled={isTranscribing}
              onChange={(e) => setLanguage(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
            >
              {LANGUAGE_PRESETS.map((opt) => (
                <option key={opt.value || "auto"} value={opt.value}>
                  {opt.label}
                </option>
              ))}
              <option value="__custom__">Custom ISO code...</option>
            </select>
            {language === "__custom__" && (
              <input
                type="text"
                placeholder="e.g. it, nl, ja"
                value={customLanguage}
                disabled={isTranscribing}
                onChange={(e) => setCustomLanguage(e.target.value)}
                className="mt-2 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100 outline-none focus:border-cyan-500"
              />
            )}
          </div>
        </div>

        {activeError && (
          <div
            role="alert"
            className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200"
          >
            {activeError}
          </div>
        )}

        <div className="flex items-center justify-between gap-4 pt-1">
          <span className="text-xs text-slate-400">
            Audio is converted to 16 kHz mono WAV before ASR inference.
          </span>
          <button
            type="submit"
            disabled={!selectedFile || isRecording || isTranscribing}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-sky-500 px-5 py-2.5 text-sm font-semibold text-slate-950 shadow-lg shadow-cyan-500/20 transition hover:from-cyan-300 hover:to-sky-400 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {isTranscribing ? (
              <>
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-950 border-t-transparent" />
                Transcribing ({processingElapsed.toFixed(1)}s)...
              </>
            ) : (
              "Transcribe Audio"
            )}
          </button>
        </div>
      </form>
    </section>
  );
}
