import type { Metadata } from "next";
import ForecastView from "@/components/forecast/ForecastView";

export const metadata: Metadata = { title: "Forecast Benchmark" };

export default function ForecastPage() {
  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-3xl font-extrabold tracking-tight">Forecast Benchmark</h1>
        <p className="mt-2 max-w-2xl text-muted">
          Five forecasting models compared on five renewable sources, using rolling-origin
          evaluation on a held-out test period.
        </p>
      </header>
      <ForecastView />
    </div>
  );
}
