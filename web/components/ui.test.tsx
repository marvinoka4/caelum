// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DataLoadError } from "@/lib/data";
import type { MethodologyData } from "@/lib/types";
import RootLayout from "@/app/layout";
import ForecastErrorNotice from "./forecast/ErrorNotice";
import Scorecard from "./forecast/Scorecard";
import type { BenchmarkData } from "./forecast/model";
import { ErrorNotice as MethodologyErrorNotice } from "./methodology/ErrorNotice";
import { Attribution, REPO_URL, Reproducibility } from "./methodology/Sections";
import FilterBar from "./overview/FilterBar";

vi.mock("@vercel/speed-insights/next", () => ({ SpeedInsights: () => null }));

afterEach(cleanup);

describe("error notice (Req 10.5)", () => {
  it("names the file that failed to load", () => {
    render(<ForecastErrorNotice error={new DataLoadError("forecasts.json", "bad shape")} />);
    const alert = screen.getByRole("alert");
    expect(alert.textContent).toContain("Data problem in forecasts.json");
    expect(alert.textContent).toContain("bad shape");
  });

  it("names the file in the methodology notice", () => {
    render(<MethodologyErrorNotice file="methodology.json" detail="HTTP 404" />);
    expect(screen.getByRole("alert").textContent).toContain("methodology.json");
  });
});

const data: BenchmarkData = {
  targets: ["wind"],
  models: ["naive", "arima"],
  unit: "GWh",
  intervalAlpha: 0.1,
  horizonDays: 7,
  series: {
    wind: {
      naive: { status: "ok", dates: [], actual: [], pred: [], lower: [], upper: [], residual: [] },
      arima: { status: "failed", message: "did not converge" },
    },
  },
  overall: {
    wind: { naive: { status: "ok", rmse: 1.5, mae: 1.2, n: 10 }, arima: { status: "failed" } },
  },
  bySeason: { wind: { naive: {}, arima: {} } },
  coverage: { wind: {} },
};

describe("scorecard failure cell (Req 11.4)", () => {
  it("marks a failed fit and records no metrics, and stays selectable", () => {
    const onSelect = vi.fn();
    render(<Scorecard data={data} target="wind" model="naive" onSelect={onSelect} />);
    const failed = screen.getByRole("button", { name: /Failed/ });
    expect(failed.textContent).toContain("No metrics recorded");
    expect(failed.getAttribute("title")).toBe("did not converge");
    expect(within(failed).queryByText(/RMSE/)).toBeNull();
    fireEvent.click(failed);
    expect(onSelect).toHaveBeenCalledWith("wind", "arima");
    expect(screen.getByText(/RMSE 1\.50/)).toBeTruthy();
  });
});

describe("source toggle (Req 12.5)", () => {
  it("reports the toggled source and reflects visibility", () => {
    const onToggleSource = vi.fn();
    render(
      <FilterBar
        years={[2020, 2021]}
        selectedYears={null}
        onYears={() => {}}
        season={null}
        onSeason={() => {}}
        visible={new Set(["wind", "solar"] as const)}
        onToggleSource={onToggleSource}
      />,
    );
    const wind = screen.getByRole("checkbox", { name: /wind/i }) as HTMLInputElement;
    const hydro = screen.getByRole("checkbox", { name: /hydro/i }) as HTMLInputElement;
    expect(wind.checked).toBe(true);
    expect(hydro.checked).toBe(false);
    fireEvent.click(hydro);
    expect(onToggleSource).toHaveBeenCalledWith("hydro");
  });
});

describe("attribution and repository link (Req 13.4, 13.6)", () => {
  const m = {
    attribution: ["Elexon (open data)", "NESO (demand data)"],
    precision: 4,
    libraries: { pandas: "2.0" },
  } as unknown as MethodologyData;

  it("lists each attribution entry", () => {
    render(<Attribution m={m} />);
    expect(screen.getByText("Elexon (open data)")).toBeTruthy();
    expect(screen.getByText("NESO (demand data)")).toBeTruthy();
  });

  it("links to the repository", () => {
    render(<Reproducibility m={m} />);
    const link = screen.getByRole("link", { name: REPO_URL });
    expect(link.getAttribute("href")).toBe(REPO_URL);
    expect(REPO_URL).toMatch(/^https:\/\/github\.com\//);
  });

  it("shows the attribution footer in the site layout", () => {
    const html = renderToStaticMarkup(<RootLayout>{null}</RootLayout>);
    const footer = html.slice(html.indexOf("<footer"), html.indexOf("</footer>"));
    expect(footer).toContain("Elexon");
    expect(footer).toContain("Sheffield");
    expect(footer).toContain("NESO");
  });
});
