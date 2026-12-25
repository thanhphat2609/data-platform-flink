// Lines over time on one scale. The pointer or the arrow keys choose a moment; "Table" shows every number.
import { useLayoutEffect, useRef, useState } from "react";
import type { Sample } from "../api";
import { exact } from "../format";
import { path, ticks } from "./chartScale";

const HEIGHT = 160;
const EDGE = { left: 48, right: 12, top: 10, bottom: 22 };
const HOUR = 3_600_000;

interface Props {
  title: string;
  hint?: string;
  unit?: string;
  max?: number; // the top of the scale, when it is known
  hours: number;
  rows: Sample[];
  series: { key: Exclude<keyof Sample, "at">; name: string }[]; // at most two: there are two colors
}

export function LineChart({ title, hint, unit = "", max, hours, rows, series }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [chosen, setChosen] = useState<number | null>(null); // index in rows
  const [asTable, setAsTable] = useState(false);
  useLayoutEffect(() => {
    const watch = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);

  const end = Date.now();
  const start = end - hours * HOUR;
  const grid = ticks(max ?? Math.max(10, ...rows.flatMap((row) => series.map(({ key }) => row[key]))));
  const x = (at: string) => EDGE.left + ((Date.parse(at) - start) / (end - start)) * (width - EDGE.left - EDGE.right);
  const y = (value: number) => HEIGHT - EDGE.bottom - (value / grid[2]) * (HEIGHT - EDGE.top - EDGE.bottom);
  // One sample a minute, or one point for each of 120 parts of the time: see /jobs/{id}/samples.
  const gap = (Math.max(3 / 60, hours / 40) / hours) * (width - EDGE.left - EDGE.right);
  const number = (value: number) => value.toLocaleString("en", { maximumFractionDigits: 1 }) + unit;
  const time = (at: number) =>
    new Date(at).toLocaleString("en-GB", hours > 24 ? { day: "numeric", month: "short" } : { timeStyle: "short" });

  const choose = (pointer: number) => {
    const distance = rows.map((row) => Math.abs(x(row.at) - pointer));
    setChosen(distance.indexOf(Math.min(...distance)));
  };
  const step = (by: number) =>
    setChosen((now) => Math.min(rows.length - 1, Math.max(0, (now ?? rows.length - 1) + by)));
  const row = chosen === null ? undefined : rows[chosen];
  const last = rows[rows.length - 1];
  return (
    <figure className="chart">
      <figcaption className="chart__head">
        <span>
          <b>{title}</b>
          {hint && <span className="chart__hint">{hint}</span>}
        </span>
        <button className="btn btn--ghost" type="button" aria-pressed={asTable} onClick={() => setAsTable(!asTable)}>
          {asTable ? "Chart" : "Table"}
        </button>
      </figcaption>
      {series.length > 1 && (
        <div className="chart__legend">
          {series.map(({ key, name }, index) => (
            <span key={key}>
              <i className={`chart__key chart__key--${index + 1}`} aria-hidden="true" />
              {name}
            </span>
          ))}
        </div>
      )}
      <div ref={box} className="chart__box" hidden={asTable}>
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          tabIndex={0}
          aria-label={`${title}. Now: ${series.map(({ key, name }) => `${name} ${number(last[key])}`).join(", ")}`}
          onPointerMove={(event) => choose(event.nativeEvent.offsetX)}
          onPointerLeave={() => setChosen(null)}
          onBlur={() => setChosen(null)}
          onKeyDown={(event) => {
            if (event.key === "ArrowLeft") step(-1);
            else if (event.key === "ArrowRight") step(1);
          }}
        >
          {grid.map((value) => (
            <g key={value}>
              <line className="chart__grid" x1={EDGE.left} x2={width - EDGE.right} y1={y(value)} y2={y(value)} />
              <text className="chart__text chart__text--y" x={EDGE.left - 8} y={y(value) + 4}>
                {value.toLocaleString("en", { notation: "compact" }) + unit}
              </text>
            </g>
          ))}
          <text className="chart__text" x={EDGE.left} y={HEIGHT - 4}>
            {time(start)}
          </text>
          <text className="chart__text chart__text--y" x={width - EDGE.right} y={HEIGHT - 4}>
            now
          </text>
          {series.map(({ key }, index) => (
            <path
              key={key}
              className={`chart__line chart__line--${index + 1}`}
              d={path(
                rows.map((one) => ({ x: x(one.at), y: y(one[key]) })),
                gap,
              )}
            />
          ))}
          {row && <line className="chart__cross" x1={x(row.at)} x2={x(row.at)} y1={EDGE.top} y2={y(0)} />}
          {(row ? [row] : [last]).flatMap((one) =>
            series.map(({ key }, index) => (
              <circle
                key={key}
                className={`chart__dot chart__dot--${index + 1}`}
                cx={x(one.at)}
                cy={y(one[key])}
                r={4}
              />
            )),
          )}
        </svg>
        {row && (
          <div className={`chart__tip${x(row.at) > width / 2 ? " chart__tip--left" : ""}`} style={{ left: x(row.at) }}>
            <span className="muted">{exact(row.at)}</span>
            {series.map(({ key, name }, index) => (
              <span key={key}>
                <i className={`chart__key chart__key--${index + 1}`} aria-hidden="true" />
                <b>{number(row[key])}</b> {name}
              </span>
            ))}
          </div>
        )}
      </div>
      {asTable && (
        <div className="chart__table">
          <table className="table">
            <thead>
              <tr>
                <th>Time</th>
                {series.map(({ key, name }) => (
                  <th key={key} className="number">
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[...rows].reverse().map((one) => (
                <tr key={one.at}>
                  <td className="nowrap">{exact(one.at)}</td>
                  {series.map(({ key }) => (
                    <td key={key} className="number">
                      {number(one[key])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </figure>
  );
}
