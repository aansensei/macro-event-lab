// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { parseMonitoring } from "../data/monitoring";
import { parseRunManifest } from "../data/runManifest";
import { contestantName, flaggedStretches, referenceLabel, stretchText } from "../lib/monitoringWords";
import { Monitoring } from "./Monitoring";
import { RunManifestSection } from "../components/RunManifestSection";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

const scores = { coverage: 0.9, coverage_lo: 0.8, coverage_hi: 0.95, mean_width: 1.5, pinball_05: 0.1, pinball_50: 0.4, pinball_95: 0.12 };
const change = { n: 40, rmse_full: 2, rmse_change: 0.25, mae_full: 1, mae_change: -0.1, largest_period: "2020-04-01", largest_share: 0.8 };
const errorRow = (end: string, rmse: number) => ({ start: "2015-01-01", end, n: 20, rmse, mae: 1, naive_rmse: 3, naive_mae: 2 });
const coverRow = (end: string, flagged: boolean) => ({ start: "2015-01-01", end, n: 20, coverage_90: flagged ? 0.7 : 0.95, coverage_90_lo: 0.5, coverage_90_hi: flagged ? 0.85 : 0.99, mean_width: 4, flagged });
const file = () => ({
  schema_version: 1, information_date: "2026-11-28", level: 0.9, windows: { gdp: 20 },
  series: [
    { target: "gdp", contestant: "naive", window: 20, errors: [errorRow("2020-04-01", 3)], coverage: [] },
    { target: "gdp", contestant: "ridge", window: 20, errors: [errorRow("2020-01-01", 1.5), errorRow("2020-04-01", 2.5)],
      coverage: [coverRow("2019-10-01", true), coverRow("2020-01-01", true), coverRow("2020-04-01", false)] },
  ],
  studies: {
    intervals: { status: "ready", created_at_utc: "2026-11-30T00:00:00Z", rows: [{ target: "gdp", scope: "all", n: 46, crossings: 2, conformal: scores, quantile: scores }] },
    ablation: { status: "inputs_changed", created_at_utc: "2026-11-30T00:00:00Z", rows: [] },
  },
});
const track = { schema_version: 1, scored: [], summary: [], late: 0, ledger_rows: 6, pending: [{ target: "gdp", reference_period: "2026-10-01", rows: 6 }], author_forecasts: [] };

let host: HTMLDivElement, root: Root;
beforeEach(() => { host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.unstubAllGlobals(); });

function serve(files: Record<string, unknown>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const name = String(url).split("/").pop()!;
    return name in files ? new Response(JSON.stringify(files[name])) : new Response("missing", { status: 404 });
  }));
}

async function show(component: () => unknown) {
  await act(async () => root.render(createElement(component as never)));
  for (let turn = 0; turn < 6; turn += 1) await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
}

it("names periods and joins neighbouring flagged windows into one stretch", () => {
  expect(referenceLabel("2020-04-01", true)).toBe("2020 Q2");
  expect(referenceLabel("2020-04-01", false)).toBe("Apr 2020");
  expect(contestantName("foundation_a")).toBe("Chronos-2");
  expect(contestantName("gas_ridge")).toBe("Ridge with gasoline");
  expect(contestantName("something_new")).toBe("something_new");
  const windows = [true, true, false, true].map((flag, index) => coverRow(`2020-0${index + 1}-01`, flag));
  const stretches = flaggedStretches(windows);
  expect(stretches).toEqual([{ first: "2020-01-01", last: "2020-02-01", windows: 2 }, { first: "2020-04-01", last: "2020-04-01", windows: 1 }]);
  expect(stretchText(stretches[0]!, false)).toBe("2 windows ending from Jan 2020 to Feb 2020.");
  expect(stretchText(stretches[1]!, false)).toBe("The window ending Apr 2020.");
});

it("refuses a monitoring file with a wrong version, share or study state", () => {
  expect(parseMonitoring(file()).series).toHaveLength(2);
  expect(() => parseMonitoring({ ...file(), schema_version: 2 })).toThrow(/Unsupported/);
  const share = file();
  share.series[1]!.coverage[0]!.coverage_90 = 1.4;
  expect(() => parseMonitoring(share)).toThrow(/share/);
  const ready = file();
  Object.assign(ready.studies.ablation, { status: "ready", rows: [{ target: "gdp", model: "ridge", group: "labor", removed: ["PAYEMS"], all: change, ex2020: null }] });
  expect(parseMonitoring(ready).studies.ablation.rows[0]!.all.largest_share).toBe(0.8);
  const state = file();
  state.studies.ablation.status = "maybe";
  expect(() => parseMonitoring(state)).toThrow(/status/);
});

it("shows the latest windows, the flagged stretch, an empty live record and the study states", async () => {
  serve({ "monitoring.json": file(), "ledger_track.json": track });
  await show(Monitoring);
  const text = host.textContent!;
  expect(text).toContain("Are the models holding up?");
  expect(text).toContain("Rolling error: Ridge");
  expect(text).toContain("2 windows ending from 2019 Q4 to 2020 Q1.");
  expect(text).toContain("6 recorded forecasts are waiting for a release.");
  expect(text).toContain("The data behind this study has changed");
  expect(text).toContain("All origins: 46 forecasts. Quantiles crossed at 2.");
  expect(text).not.toMatch(/\bwinner\b|\bbest\b/i);
  expect(host.querySelectorAll(".rolling-svg")).toHaveLength(2);
});

it("reads one window at a time with the arrow keys", async () => {
  serve({ "monitoring.json": file(), "ledger_track.json": track });
  await show(Monitoring);
  const chart = host.querySelector<SVGSVGElement>(".rolling-svg")!;
  const readout = () => host.querySelector(".rolling-readout")!.textContent;
  expect(readout()).toBe("Window ending 2020 Q2: Ridge 2.50, Naive 3.00.");
  await act(async () => { chart.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true })); });
  expect(readout()).toBe("Window ending 2020 Q1: Ridge 1.50, Naive 3.00.");
});

it("says calmly that the file is not there when a deploy reused older data", async () => {
  serve({});
  await show(Monitoring);
  expect(host.textContent).toContain("has not been published yet");
});

it("shows the build record with a commit link, and a plain note when there is none", async () => {
  const hash = "a".repeat(64);
  const manifest = { schema_version: 1, built_at_utc: "2026-11-30T14:30:00Z", information_date: "2026-11-30", source_commit: "b".repeat(40),
    python: "3.12.7", packages: { numpy: "2.5.5" }, constants: { ridge_penalties: [0.1, 1], monitoring_windows: { gdp: 20 } },
    inputs: [{ table: "alfred_observations", rows: 1200, sha256: hash }], scores: { rows: 62, sha256: hash } };
  expect(parseRunManifest(manifest).constants).toEqual([["ridge penalties", "0.1, 1"], ["monitoring windows", "gdp 20"]]);
  expect(() => parseRunManifest({ ...manifest, source_commit: "main" })).toThrow(/hexadecimal/);
  serve({ "run_manifest.json": manifest });
  await show(RunManifestSection);
  expect(host.textContent).toContain("Input alfred_observations (1,200 rows)");
  expect(host.querySelector("a")?.getAttribute("target")).toBe("_blank");
  await act(async () => root.unmount());
  root = createRoot(host);
  serve({});
  await show(RunManifestSection);
  expect(host.textContent).toContain("No build record has been published yet");
});
