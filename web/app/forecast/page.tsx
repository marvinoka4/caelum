import type { Metadata } from "next";
import ForecastView from "@/components/forecast/ForecastView";

export const metadata: Metadata = { title: "Forecast Benchmark" };

export default function ForecastPage() {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Forecast Benchmark</h1>
      <p className="text-sm text-slate-600">
        Five forecasting models compared on five renewable sources, using rolling-origin
        evaluation on a held-out test period.
      </p>
      <ForecastView />
    </div>
  );
}
