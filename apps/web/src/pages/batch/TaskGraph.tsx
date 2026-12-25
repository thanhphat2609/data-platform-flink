import type { ReactNode } from "react";
import type { Task } from "../../api";
import { NODE, place } from "./layout";

interface Props {
  tasks: Task[];
  chosen: string;
  onChoose: (task: string) => void;
  detail: (task: Task) => ReactNode; // the second line of each task
}

/** The tasks from left to right: each one starts when those on its left have succeeded. */
export function TaskGraph({ tasks, chosen, onChoose, detail }: Props) {
  const { nodes, lines, width, height } = place(tasks);
  return (
    <div className="graph" role="group" aria-label="Tasks">
      <div className="graph__area" style={{ width, height }}>
        <svg width={width} height={height} aria-hidden="true">
          {lines.map(({ key, path }) => (
            <path key={key} d={path} />
          ))}
        </svg>
        {nodes.map(({ name, x, y }, index) => (
          <button
            key={index}
            className="graph__task"
            type="button"
            aria-pressed={name === chosen}
            title={tasks[index].depends_on.length ? `After ${tasks[index].depends_on.join(", ")}` : "Starts first"}
            style={{ left: x, top: y, width: NODE.width, height: NODE.height }}
            onClick={() => onChoose(name)}
          >
            <span className="graph__name">{name || "(no name)"}</span>
            {detail(tasks[index])}
          </button>
        ))}
      </div>
    </div>
  );
}
