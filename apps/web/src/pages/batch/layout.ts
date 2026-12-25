// Where each task stands in the graph: a column to the right of every task that it waits for.
import type { Task } from "../../api";

export const NODE = { width: 180, height: 56 };
const GAP = { x: 56, y: 16 };

export interface Placed {
  name: string;
  x: number;
  y: number;
}

export function place(tasks: Task[]) {
  const column = new Map<string, number>();
  const columnOf = (task: Task, path: string[] = []): number => {
    if (!column.has(task.name)) {
      // While somebody edits, two tasks can wait for each other: the path ends such a circle.
      const before = tasks.filter(({ name }) => task.depends_on.includes(name) && !path.includes(name));
      const found = Math.max(-1, ...before.map((one) => columnOf(one, [...path, task.name]))) + 1;
      column.set(task.name, found);
    }
    return column.get(task.name)!;
  };
  const rows: number[] = [];
  const nodes = tasks.map((task): Placed => {
    const at = columnOf(task);
    rows[at] = (rows[at] ?? 0) + 1;
    return { name: task.name, x: at * (NODE.width + GAP.x), y: (rows[at] - 1) * (NODE.height + GAP.y) };
  });
  const lines = tasks.flatMap((task) =>
    task.depends_on.flatMap((before) => {
      const from = nodes.find(({ name }) => name === before);
      const to = nodes.find(({ name }) => name === task.name);
      return from && to ? [{ key: `${before}>${task.name}`, path: curve(from, to) }] : [];
    }),
  );
  const width = Math.max(0, ...nodes.map(({ x }) => x + NODE.width));
  const height = Math.max(0, ...nodes.map(({ y }) => y + NODE.height));
  return { nodes, lines, width, height };
}

function curve(from: Placed, to: Placed): string {
  const [x1, y1] = [from.x + NODE.width, from.y + NODE.height / 2];
  const [x2, y2] = [to.x, to.y + NODE.height / 2];
  const middle = (x1 + x2) / 2;
  return `M ${x1} ${y1} C ${middle} ${y1}, ${middle} ${y2}, ${x2} ${y2}`;
}
