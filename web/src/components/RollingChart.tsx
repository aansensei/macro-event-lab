import { useId, useState, type KeyboardEvent, type PointerEvent } from "react";

import { useWidth } from "../hooks/useWidth";
import { niceTicks } from "../lib/charts";

export interface RollingLine { label: string; values: (number | null)[]; tone: "model" | "naive" }

interface Props {
  label: string;
  ends: string[];
  lines: RollingLine[];
  format: (value: number) => string;
  describeEnd: (end: string) => string;
  band?: { low: number[]; high: number[] };
  reference?: { value: number; label: string };
  marked?: boolean[];
  markedLabel?: string;
  domain?: [number, number];
}

const PAD_L = 52;
const PAD_R = 12;
const PAD_T = 12;
const PAD_B = 32;

// a line chart of rolling windows: point at it, or focus it and use the arrow keys, to read one window
export function RollingChart({ label, ends, lines, format, describeEnd, band, reference, marked, markedLabel, domain }: Props) {
  const [ref, measured] = useWidth<HTMLDivElement>();
  const [picked, setPicked] = useState<number | null>(null);
  const readoutId = useId();
  const count = ends.length;
  const active = picked === null || picked >= count ? count - 1 : picked;
  const width = measured > 0 ? measured : 640;
  const height = width < 420 ? 220 : 280;
  const plotW = Math.max(40, width - PAD_L - PAD_R);
  const plotH = height - PAD_T - PAD_B;
  const values = [...lines.flatMap((line) => line.values), ...(band ? [...band.low, ...band.high] : []), ...(reference ? [reference.value] : [])]
    .filter((value): value is number => value !== null);
  const low = domain ? domain[0] : 0;
  const high = domain ? domain[1] : Math.max(...values, 0) * 1.08 || 1;
  const x = (index: number) => PAD_L + (count === 1 ? plotW / 2 : (index / (count - 1)) * plotW);
  const y = (value: number) => PAD_T + plotH - ((value - low) / (high - low)) * plotH;
  const path = (series: (number | null)[]) => series.reduce((out, value, index) => {
    if (value === null) return out;
    const start = index === 0 || series[index - 1] === null;
    return `${out}${start ? "M" : "L"}${x(index).toFixed(1)} ${y(value).toFixed(1)}`;
  }, "");
  const labelled = width < 420 ? [0, count - 1] : [0, Math.floor((count - 1) / 2), count - 1];
  const readout = `Window ending ${describeEnd(ends[active]!)}: ${lines.map((line) => {
    const value = line.values[active];
    return `${line.label} ${value === null || value === undefined ? "not available" : format(value)}`;
  }).join(", ")}${marked?.[active] && markedLabel ? `. ${markedLabel}` : ""}.`;

  function point(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const position = ((event.clientX - box.left) / (box.width || width)) * width;
    setPicked(Math.max(0, Math.min(count - 1, Math.round(((position - PAD_L) / plotW) * (count - 1)))));
  }

  function key(event: KeyboardEvent<SVGSVGElement>) {
    const step = event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : 0;
    if (!step && event.key !== "Home" && event.key !== "End") return;
    event.preventDefault();
    setPicked(event.key === "Home" ? 0 : event.key === "End" ? count - 1 : Math.max(0, Math.min(count - 1, active + step)));
  }

  return <figure className="rolling-figure">
    <ul className="rolling-legend">
      {lines.map((line) => <li key={line.label} className={`rolling-key rolling-key-${line.tone}`}>{line.label}</li>)}
      {reference && <li className="rolling-key rolling-key-reference">{reference.label}</li>}
      {marked?.some(Boolean) && markedLabel && <li className="rolling-key rolling-key-flag">{markedLabel}</li>}
    </ul>
    <p className="rolling-readout num" id={readoutId} aria-live="polite">{readout}</p>
    <div ref={ref} className="chart-box">
      <svg className="chart-svg rolling-svg" viewBox={`0 0 ${width} ${height}`} width={width} height={height} role="img"
        aria-label={`${label}. Use the left and right arrow keys to read each window.`} aria-describedby={readoutId}
        tabIndex={0} onPointerMove={point} onPointerDown={point} onKeyDown={key}>
        {niceTicks(low, high, 4).filter((tick) => tick >= low && tick <= high).map((tick) => <g key={tick}>
          <line className="rolling-grid" x1={PAD_L} x2={width - PAD_R} y1={y(tick)} y2={y(tick)} />
          <text className="rolling-tick" x={PAD_L - 8} y={y(tick) + 4} textAnchor="end">{format(tick)}</text>
        </g>)}
        {labelled.map((index, position) => <text key={`${position}-${index}`} className="rolling-tick" x={x(index)} y={height - 10}
          textAnchor={position === 0 ? "start" : position === labelled.length - 1 ? "end" : "middle"}>{describeEnd(ends[index]!)}</text>)}
        {band && <path className="rolling-band" d={`${path(band.high)}${[...band.low].map((value, index) => ({ value, index })).reverse()
          .map(({ value, index }) => `L${x(index).toFixed(1)} ${y(value).toFixed(1)}`).join("")}Z`} />}
        {reference && <line className="rolling-reference" x1={PAD_L} x2={width - PAD_R} y1={y(reference.value)} y2={y(reference.value)} />}
        {[...lines].reverse().map((line) => <path key={line.label} className={`rolling-line rolling-line-${line.tone}`} d={path(line.values)} />)}
        {marked?.map((flag, index) => flag && lines[0]?.values[index] !== null
          ? <circle key={index} className="rolling-flag" cx={x(index)} cy={y(lines[0]!.values[index]!)} r={3} /> : null)}
        <line className="rolling-cursor" x1={x(active)} x2={x(active)} y1={PAD_T} y2={PAD_T + plotH} />
      </svg>
    </div>
  </figure>;
}
