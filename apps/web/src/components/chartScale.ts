// The numbers behind a chart: where the lines of the grid are, and where a line has a hole.

export interface Point {
  x: number;
  y: number;
}

/** A round number at or above `value`, and the steps up to it: 0, 25, 50. */
export function ticks(value: number): number[] {
  const step = [1, 2, 2.5, 5, 10].map((one) => one * 10 ** Math.floor(Math.log10(value / 2 || 1)));
  const size = step.find((one) => one * 2 >= value) ?? 1;
  return [0, size, 2 * size];
}

/** An SVG path. Points further apart than `gap` are not joined: the job did not run in between. */
export function path(points: Point[], gap: number): string {
  return points
    .map(({ x, y }, index) => {
      const joined = index > 0 && x - points[index - 1].x <= gap;
      return `${joined ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join("");
}
