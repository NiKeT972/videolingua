import type { Metadata } from "next";
import Link from "next/link";
import { ServerStatus } from "@/components/ServerStatus";
import "./globals.css";

export const metadata: Metadata = {
  title: "VideoLingua: dub videos into Indian and global languages",
  description:
    "Upload a video and get it back dubbed in Hindi, Kannada, Tamil and 12 more languages, with subtitles and a translation check.",
};

const FONTS =
  "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700" +
  "&family=IBM+Plex+Sans+Devanagari:wght@400;600&family=Noto+Sans+Kannada:wght@400;600" +
  "&family=Noto+Sans+Tamil:wght@400;600&family=Noto+Sans+Bengali:wght@400;600&display=swap";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link rel="stylesheet" href={FONTS} />
      </head>
      <body className="flex min-h-screen flex-col">
        <header className="border-b border-edge bg-canvas/85 backdrop-blur supports-[backdrop-filter]:bg-canvas/70 sticky top-0 z-20">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-3.5 sm:px-8">
            <Link href="/" className="flex items-center gap-2.5" aria-label="VideoLingua home">
              <Logo />
              <span className="text-[17px] font-semibold tracking-tight">VideoLingua</span>
            </Link>
            <div className="flex items-center gap-5 text-sm">
              <ServerStatus />
              <a
                href="https://github.com/NiKeT972/videolingua"
                target="_blank"
                rel="noreferrer"
                className="hidden text-muted hover:text-fg sm:inline"
              >
                Source code
              </a>
            </div>
          </div>
        </header>
        <main className="flex-1">{children}</main>
        <footer className="border-t border-edge">
          <div className="mx-auto flex max-w-6xl flex-wrap justify-between gap-3 px-5 py-6 text-[13px] text-muted sm:px-8">
            <p>Voices are AI-generated. Label dubbed videos as synthetic when you share them.</p>
            <p>
              Built by{" "}
              <a className="text-fg underline-offset-2 hover:underline" href="https://niket-korgaonkar.vercel.app">
                Niket Korgaonkar
              </a>
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}

function Logo() {
  // Two offset speech lanes: the original line and its dub.
  return (
    <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
      <rect width="28" height="28" rx="6" fill="#23232b" />
      <rect x="5" y="8" width="12" height="4" rx="2" fill="#8b7cf6" />
      <rect x="10" y="16" width="13" height="4" rx="2" fill="#f5a524" />
    </svg>
  );
}
