import type { CoverageWindow } from "../data/monitoring";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const CONTESTANT_NAMES: Record<string, string> = {
  naive: "Naive", ar: "Autoregression", ridge: "Ridge", factor_ridge: "Factors and ridge", lasso: "LASSO",
  ensemble: "Online ensemble", spf: "Professional forecasters", yield_ridge: "Ridge with yield spread",
  gas_ridge: "Ridge with gasoline", foundation_a: "Chronos-2", foundation_b: "TimesFM 2.5", lightgbm: "LightGBM",
};

export const GROUP_NAMES: Record<string, string> = {
  labor: "Labor market", production_housing: "Production and housing", spending: "Consumer spending", own_past: "The number's own past",
};

export function contestantName(id: string): string {
  return CONTESTANT_NAMES[id] ?? id;
}

// a reference period as a reader says it: a quarter for GDP growth, a month for the monthly numbers
export function referenceLabel(period: string, quarterly: boolean): string {
  const month = Number(period.slice(5, 7));
  return quarterly ? `${period.slice(0, 4)} Q${Math.floor((month - 1) / 3) + 1}` : `${MONTHS[month - 1]} ${period.slice(0, 4)}`;
}

export interface Stretch { first: string; last: string; windows: number }

// neighbouring flagged windows belong to one stretch, named by the periods in which its first and last window end
export function flaggedStretches(windows: CoverageWindow[]): Stretch[] {
  const out: Stretch[] = [];
  let open: Stretch | null = null;
  for (const window of windows) {
    if (!window.flagged) { open = null; continue; }
    if (open) { open.last = window.end; open.windows += 1; continue; }
    open = { first: window.end, last: window.end, windows: 1 };
    out.push(open);
  }
  return out;
}

export function stretchText(stretch: Stretch, quarterly: boolean): string {
  const first = referenceLabel(stretch.first, quarterly);
  if (stretch.windows === 1) return `The window ending ${first}.`;
  return `${stretch.windows} windows ending from ${first} to ${referenceLabel(stretch.last, quarterly)}.`;
}
