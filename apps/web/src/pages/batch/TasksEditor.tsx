import type { EditorView } from "@codemirror/view";
import { Plus, Trash2 } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { api, type Task } from "../../api";
import { SqlEditor } from "../../components/SqlEditor";
import { Field, useLoad } from "../../components/ui";
import { OutputSelect } from "../jobs/OutputSelect";
import { TaskGraph } from "./TaskGraph";

interface Props {
  tasks: Task[];
  zone: string;
  onChange: (tasks: Task[]) => void;
}

/** The graph of the tasks, and below it the chosen one to edit. */
export function TasksEditor({ tasks, zone, onChange }: Props) {
  const tables = useLoad(api.tables);
  const editor = useRef<EditorView | null>(null);
  const [at, setAt] = useState(0);
  const [round, setRound] = useState(0); // another task in the editor: the editor starts again
  const task = tasks[at];
  const names = useMemo(
    () => Object.fromEntries((tables.data ?? []).map((t) => [t.name, t.columns.map((column) => column.name)])),
    [tables.data],
  );
  const open = (index: number) => {
    setAt(index);
    setRound((now) => now + 1);
  };
  const set = (change: Partial<Task>) =>
    onChange(tasks.map((one, index) => (index === at ? { ...one, ...change } : one)));

  /** The tasks after this one follow its new name. */
  const rename = (name: string) =>
    onChange(
      tasks.map((one, index) => ({
        ...one,
        name: index === at ? name : one.name,
        depends_on: one.depends_on.map((before) => (before === task.name ? name : before)),
      })),
    );

  const add = () => {
    let number = tasks.length + 1;
    while (tasks.some(({ name }) => name === `task_${number}`)) number += 1;
    onChange([...tasks, { name: `task_${number}`, sql: "", output: "", depends_on: [task.name], parallelism: 1 }]);
    open(tasks.length);
  };

  const remove = () => {
    const rest = tasks.filter((_, index) => index !== at);
    onChange(rest.map((one) => ({ ...one, depends_on: one.depends_on.filter((name) => name !== task.name) })));
    open(0);
  };

  const check = async (sql: string) => (task.output ? (await api.checkTask(sql, task.output, zone)).problem : null);

  return (
    <section className="panel job-form" aria-label="Tasks">
      <div className="toolbar">
        <h2>Tasks</h2>
        <button className="btn btn--secondary" type="button" onClick={add}>
          <Plus size={14} aria-hidden="true" />
          Add a task
        </button>
      </div>
      <TaskGraph
        tasks={tasks}
        chosen={task.name}
        onChoose={(name) => open(tasks.findIndex((one) => one.name === name))}
        detail={(one) => <span className="muted small">{one.output ? `→ ${one.output}` : "not complete"}</span>}
      />
      <div className="form-grid">
        <Field label="Task name">
          <input
            className="mono"
            value={task.name}
            onChange={(event) => rename(event.target.value)}
            pattern="[a-z][a-z0-9_]*"
            title="Start with a small letter; then small letters, digits and _"
            maxLength={63}
            required
          />
        </Field>
        <OutputSelect
          value={task.output}
          onChange={(output) => set({ output })}
          tables={tables}
          plan={() => api.planTask(task.sql, zone)}
        />
        <Field label="Parallelism" hint="How many slots it uses. Start with 1">
          <input
            type="number"
            min={1}
            max={128}
            value={task.parallelism}
            onChange={(event) => set({ parallelism: Number(event.target.value) })}
            required
          />
        </Field>
      </div>
      {tasks.length > 1 && (
        <fieldset className="columns">
          <legend>Starts after</legend>
          <div className="key-picker">
            {tasks
              .filter((one) => one !== task)
              .map(({ name }) => (
                <label key={name}>
                  <input
                    type="checkbox"
                    checked={task.depends_on.includes(name)}
                    onChange={(event) =>
                      set({
                        depends_on: event.target.checked
                          ? [...task.depends_on, name]
                          : task.depends_on.filter((other) => other !== name),
                      })
                    }
                  />
                  <code>{name}</code>
                </label>
              ))}
          </div>
        </fieldset>
      )}
      <div className="job-form__sql">
        <SqlEditor
          key={round}
          label="SQL of the task"
          initial={task.sql}
          names={names}
          onChange={(sql) => set({ sql })}
          onRun={() => undefined}
          check={check}
          view={editor}
        />
      </div>
      <p className="muted small">
        <code>{"{{ start }}"}</code> and <code>{"{{ end }}"}</code> are the period of the run, for example{" "}
        <code>{"WHERE order_time >= {{ start }} AND order_time < {{ end }}"}</code>. <code>{"{{ day }}"}</code> is its
        first day.
      </p>
      {tasks.length > 1 && (
        <div>
          <button className="btn btn--ghost" type="button" onClick={remove}>
            <Trash2 size={14} aria-hidden="true" />
            Remove {task.name}
          </button>
        </div>
      )}
    </section>
  );
}
