import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "VideoLingua - AI video dubbing",
  description: "Transcribe, translate, check and dub videos into Indian and global languages.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <header className="bg-navy-900 text-white">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
            <Link href="/" className="flex items-center gap-2.5">
              <span className="grid h-8 w-8 place-items-center rounded-md bg-white text-sm font-bold text-navy-900">
                VL
              </span>
              <span className="text-lg font-semibold tracking-tight">VideoLingua</span>
            </Link>
            <nav className="flex gap-6 text-sm text-slate-300">
              <Link href="/" className="hover:text-white">
                New dub
              </Link>
              <a
                href="https://github.com/NiKeT972/videolingua"
                className="hover:text-white"
                target="_blank"
                rel="noreferrer"
              >
                GitHub
              </a>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-6 py-10">{children}</main>
        <footer className="border-t border-slate-200 py-6 text-center text-xs text-slate-500">
          AI-generated voices. Dubbed videos should be labelled as synthetic when shared.
        </footer>
      </body>
    </html>
  );
}
