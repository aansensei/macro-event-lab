import type { Arena, ArenaScore, ArenaWindow, Contestant, ForecastInterval, TargetId } from "../data/arena";

export interface LeaderboardRow extends ArenaScore {
  contestantInfo: Contestant; rank: number | null; relative: number | null;
  // share of the contestant's total squared error that comes from its single worst period
  worstShare: number | null;
  // RMSE over the contestant's periods outside 2020, a sensitivity check beside the scored RMSE
  rmseWithout2020: number | null;
  // that RMSE against the naive RMSE over the same periods, in percent
  relativeWithout2020: number | null;
}

// the periods in which a contestant made a forecast that has been scored, as period start dates
function scoredPeriods(arena: Arena, target: TargetId, contestant: string, window: ArenaWindow = "all"): Set<string> {
  const periods = new Set<string>();
  const audit = window === "clean" ? arena.leakage.find((row) => row.contestant === contestant) : undefined;
  const foundation = arena.contestants.find((row) => row.id === contestant)?.kind === "foundation";
  if (window === "clean" && foundation && (!audit || (audit.cutoff_rule !== "none" && audit.cutoff === null))) return periods;
  for (const row of arena.forecasts) {
    if (audit?.cutoff && row.made_on <= audit.cutoff) continue;
    const value = row.values[contestant];
    if (row.target === target && row.actual !== null && value !== null && value !== undefined) periods.add(row.period);
  }
  return periods;
}

// root mean squared error over the given periods, leaving out those that start in `skipYear`, or null with none left
export function rmseOverPeriods(
  arena: Arena, target: TargetId, contestant: string, periods: Set<string>, skipYear?: number,
): number | null {
  let sum = 0;
  let count = 0;
  for (const row of arena.forecasts) {
    const value = row.values[contestant];
    if (row.target !== target || row.actual === null || value === null || value === undefined) continue;
    if (!periods.has(row.period)) continue;
    if (skipYear !== undefined && row.period.startsWith(`${skipYear}-`)) continue;
    sum += (row.actual - value) ** 2;
    count += 1;
  }
  return count > 0 ? Math.sqrt(sum / count) : null;
}

// root mean squared error over the periods that do not start in the given year, or null with none left
export function rmseWithoutYear(arena: Arena, target: TargetId, contestant: string, year: number): number | null {
  return rmseOverPeriods(arena, target, contestant, scoredPeriods(arena, target, contestant), year);
}

export function worstPeriodShare(arena: Arena, target: TargetId, contestant: string, periods?: Set<string>): number | null {
  const squares: number[] = [];
  for (const row of arena.forecasts) {
    const value = row.values[contestant];
    if (row.target !== target || row.actual === null || value === null || value === undefined) continue;
    if (periods && !periods.has(row.period)) continue;
    squares.push((row.actual - value) ** 2);
  }
  const total = squares.reduce((sum, square) => sum + square, 0);
  return squares.length > 0 && total > 0 ? Math.max(...squares) / total : null;
}
export type ArenaSort = "rmse" | "mae" | "coverage_90" | "n" | "label";

export function relativeToNaive(rmse: number | null, naiveRmse: number | null): number | null {
  if (rmse === null || naiveRmse === null || !Number.isFinite(rmse) || !Number.isFinite(naiveRmse)
    || rmse < 0 || naiveRmse <= 0) return null;
  const relative = 100 * (rmse / naiveRmse - 1);
  return Number.isFinite(relative) ? relative : null;
}

export function leaderboardRows(arena: Arena, target: TargetId, window: ArenaWindow): LeaderboardRow[] {
  const scores = arena.scores.filter((score) => score.target === target && score.window === window);
  const ordered = [...scores].sort((a, b) => (a.rmse ?? Infinity) - (b.rmse ?? Infinity)
    || a.contestant.localeCompare(b.contestant));
  let rank = 0;
  return ordered.map((score, index) => {
    // every comparison with the naive forecast uses only the periods this contestant forecast
    const periods = scoredPeriods(arena, target, score.contestant, window);
    const naiveSame = rmseOverPeriods(arena, target, "naive", periods);
    const without = window === "all" ? rmseOverPeriods(arena, target, score.contestant, periods, 2020) : null;
    const naiveWithout = window === "all" ? rmseOverPeriods(arena, target, "naive", periods, 2020) : null;
    if (score.rmse !== null && (index === 0 || score.rmse !== ordered[index - 1]?.rmse)) rank = index + 1;
    return { ...score, contestantInfo: arena.contestants.find((entry) => entry.id === score.contestant)!,
      rank: score.rmse === null ? null : rank, relative: relativeToNaive(score.rmse, naiveSame),
      worstShare: worstPeriodShare(arena, target, score.contestant, periods),
      rmseWithout2020: without, relativeWithout2020: relativeToNaive(without, naiveWithout) };
  });
}

export function sortLeaderboard(rows: LeaderboardRow[], sort: ArenaSort, direction: "asc" | "desc"): LeaderboardRow[] {
  return [...rows].sort((a, b) => {
    if (sort === "label") return (direction === "asc" ? 1 : -1) * a.contestantInfo.label.localeCompare(b.contestantInfo.label);
    const first = a[sort]; const second = b[sort];
    if (first === null) return second === null ? a.contestant.localeCompare(b.contestant) : 1;
    if (second === null) return -1;
    return (direction === "asc" ? first - second : second - first) || a.contestant.localeCompare(b.contestant);
  });
}

export function intervalCovered(actual: number | null, interval: ForecastInterval | null | undefined): boolean | null {
  if (actual === null || !Number.isFinite(actual) || !interval || interval.lo === null || interval.hi === null
    || !Number.isFinite(interval.lo) || !Number.isFinite(interval.hi) || interval.lo > interval.hi) return null;
  return interval.lo <= actual && actual <= interval.hi;
}

export function arenaRange(values: (number | null)[]): { maximum: number; clipped: boolean[] } {
  const sizes = values.filter((value): value is number => value !== null && Number.isFinite(value))
    .map(Math.abs).sort((a, b) => a - b);
  const cap = sizes[Math.min(sizes.length - 1, Math.floor(sizes.length * 0.98))] ?? 0;
  const maximum = Math.max(0.1, cap * 1.15);
  return { maximum, clipped: values.map((value) => value !== null && Math.abs(value) > maximum) };
}

// how many contestants have a score for each target, so a page can say where results are thin
export function contestantsPerTarget(arena: Arena): { label: string; count: number }[] {
  return arena.targets.map((target) => ({
    label: target.label,
    count: new Set(arena.scores.filter((s) => s.target === target.id && s.window === "all" && s.rmse !== null)
      .map((s) => s.contestant)).size,
  }));
}
