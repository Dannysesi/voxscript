import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "VoxScript — Audio Intelligence & Transcription Studio",
  description:
    "Interactive frontend for live voice recording, audio uploads, and Whisper transcription.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full dark antialiased">
      <body className="min-h-full bg-slate-950 text-slate-100 font-sans selection:bg-cyan-500/30 selection:text-cyan-100">
        {children}
      </body>
    </html>
  );
}
