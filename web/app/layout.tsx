import type { Metadata } from "next";
import Link from "next/link";
import { SpeedInsights } from "@vercel/speed-insights/next";
import { Analytics } from "@vercel/analytics/next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Caelum | UK renewable energy analysis",
    template: "%s | Caelum",
  },
  description:
    "Caelum explores UK renewable generation trends and benchmarks forecasting models on open data.",
};

const NAV = [
  { href: "/", label: "Overview" },
  { href: "/forecast", label: "Forecast Benchmark" },
  { href: "/methodology", label: "Methodology" },
];

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col bg-slate-50 text-slate-900 antialiased">
        <header className="border-b border-slate-200 bg-white">
          <nav className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
            <span className="text-lg font-semibold">Caelum</span>
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="text-sm text-slate-600 hover:text-slate-900"
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
          {children}
        </main>
        <footer className="border-t border-slate-200 bg-white">
          <p className="mx-auto max-w-6xl px-4 py-4 text-xs text-slate-500">
            Data attribution: generation data from Elexon and the University of
            Sheffield (PV_Live). Demand data from NESO.
          </p>
        </footer>
        <SpeedInsights />
        <Analytics />
      </body>
    </html>
  );
}
