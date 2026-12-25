import type { Column } from "../../api";

interface Props {
  columns: Column[];
  chosen: string[];
  onChange: (chosen: string[]) => void;
  hint: string;
}

/** The columns that say which row a message is about. */
export function KeyPicker({ columns, chosen, onChange, hint }: Props) {
  const toggle = (name: string) =>
    onChange(chosen.includes(name) ? chosen.filter((other) => other !== name) : [...chosen, name]);
  return (
    <fieldset className="columns">
      <legend>Key</legend>
      <p className="muted small">{hint}</p>
      <div className="key-picker">
        {columns
          .filter((column) => column.name)
          .map(({ name }) => (
            <label key={name}>
              <input type="checkbox" checked={chosen.includes(name)} onChange={() => toggle(name)} />
              <code>{name}</code>
            </label>
          ))}
      </div>
    </fieldset>
  );
}
