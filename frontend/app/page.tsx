"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AudioCapturePanel } from "@/components/AudioCapturePanel";
import { HeaderBar } from "@/components/HeaderBar";
import { HistorySidebar } from "@/components/HistorySidebar";
import { TranscriptViewer } from "@/components/TranscriptViewer";
import {
  fetchHealth,
  fetchTranscriptionById,
  fetchTranscriptions,
  transcribeAudio,
} from "@/lib/api";
import type {
  HealthResponse,
  TranscriptionResponse,
  WhisperModelSize,
} from "@/lib/types";

export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [checkingHealth, setCheckingHealth] = useState(true);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const [historyItems, setHistoryItems] = useState<TranscriptionResponse[]>([]);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [loadingHistory, setLoadingHistory] = useState(false);

  const [activeTranscription, setActiveTranscription] =
    useState<TranscriptionResponse | null>(null);
  const [sessionPreviewUrl, setSessionPreviewUrl] = useState<string | null>(
    null
  );
  const [sessionTranscriptionId, setSessionTranscriptionId] = useState<
    string | null
  >(null);

  const previewUrlRef = useRef<string | null>(null);
  const sessionPreviewUrlRef = useRef<string | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current);
      if (
        sessionPreviewUrlRef.current &&
        sessionPreviewUrlRef.current !== previewUrlRef.current
      ) {
        URL.revokeObjectURL(sessionPreviewUrlRef.current);
      }
    };
  }, []);

  const refreshHealth = useCallback(async () => {
    setCheckingHealth(true);
    try {
      const data = await fetchHealth();
      setHealth(data);
      setHealthError(null);
    } catch (err) {
      setHealth(null);
      setHealthError(
        err instanceof Error ? err.message : "Unable to reach VoxScript API."
      );
    } finally {
      setCheckingHealth(false);
    }
  }, []);

  const refreshHistory = useCallback(async () => {
    setLoadingHistory(true);
    try {
      const data = await fetchTranscriptions(30, 0);
      setHistoryItems(data.items);
      setHistoryTotal(data.total);
    } catch {
      // Keep UI usable even if initial history load fails while backend is offline.
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function loadInitialState() {
      try {
        const data = await fetchHealth();
        if (!active) return;
        setHealth(data);
        setHealthError(null);
      } catch (err) {
        if (!active) return;
        setHealth(null);
        setHealthError(
          err instanceof Error ? err.message : "Unable to reach VoxScript API."
        );
      } finally {
        if (active) setCheckingHealth(false);
      }

      try {
        const historyData = await fetchTranscriptions(30, 0);
        if (!active) return;
        setHistoryItems(historyData.items);
        setHistoryTotal(historyData.total);
      } catch {
        // Keep UI usable even if initial history load fails.
      } finally {
        if (active) setLoadingHistory(false);
      }
    }

    void loadInitialState();
    return () => {
      active = false;
    };
  }, []);

  const handleFileReady = useCallback(
    (file: File | null, nextUrl: string | null) => {
      if (
        previewUrlRef.current &&
        previewUrlRef.current !== sessionPreviewUrlRef.current
      ) {
        URL.revokeObjectURL(previewUrlRef.current);
      }
      previewUrlRef.current = nextUrl;
      setSelectedFile(file);
      setPreviewUrl(nextUrl);
      setSubmitError(null);
    },
    []
  );

  const handleTranscribe = useCallback(
    async ({
      file,
      modelSize,
      language,
    }: {
      file: File;
      modelSize: WhisperModelSize;
      language: string;
    }) => {
      setIsTranscribing(true);
      setSubmitError(null);
      try {
        const result = await transcribeAudio({ file, modelSize, language });
        setActiveTranscription(result);

        if (
          sessionPreviewUrlRef.current &&
          sessionPreviewUrlRef.current !== previewUrlRef.current
        ) {
          URL.revokeObjectURL(sessionPreviewUrlRef.current);
        }
        sessionPreviewUrlRef.current = previewUrlRef.current;
        setSessionPreviewUrl(previewUrlRef.current);
        setSessionTranscriptionId(result.id);

        setHistoryItems((prev) => [
          result,
          ...prev.filter((item) => item.id !== result.id),
        ]);
        setHistoryTotal((prev) => prev + 1);
      } catch (err) {
        setSubmitError(
          err instanceof Error
            ? err.message
            : "Transcription failed unexpectedly."
        );
      } finally {
        setIsTranscribing(false);
      }
    },
    []
  );

  const handleSelectHistory = useCallback(async (item: TranscriptionResponse) => {
    setActiveTranscription(item);
    try {
      const fresh = await fetchTranscriptionById(item.id);
      setActiveTranscription(fresh);
    } catch {
      // Fall back to item already present in list if individual fetch fails.
    }
  }, []);

  return (
    <div className="flex min-h-screen flex-col">
      <HeaderBar
        health={health}
        healthError={healthError}
        checkingHealth={checkingHealth}
        onRefreshHealth={() => void refreshHealth()}
      />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-8">
            <AudioCapturePanel
              selectedFile={selectedFile}
              previewUrl={previewUrl}
              isTranscribing={isTranscribing}
              errorMessage={submitError}
              onFileReady={handleFileReady}
              onTranscribe={handleTranscribe}
            />

            <TranscriptViewer
              transcription={activeTranscription}
              activePreviewUrl={sessionPreviewUrl}
              matchesLocalAudio={
                Boolean(activeTranscription) &&
                activeTranscription?.id === sessionTranscriptionId
              }
            />
          </div>

          <div className="lg:col-span-4">
            <HistorySidebar
              items={historyItems}
              total={historyTotal}
              selectedId={activeTranscription?.id ?? null}
              loading={loadingHistory}
              onSelect={(item) => void handleSelectHistory(item)}
              onRefresh={() => void refreshHistory()}
            />
          </div>
        </div>
      </main>
    </div>
  );
}
