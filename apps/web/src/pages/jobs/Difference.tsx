import type { Difference as Result, Row } from "../../api";
import { cell, plural } from "../../format";

interface Props {
  result: Result;
  version: number;
  against: number | null;
}

/** Examples of the rows that two versions do not agree on. A changed value shows both. */
export function Difference({ result, version, against }: Props) {
  const { examples, columns, new_columns, gone_columns } = result;
  const names = Object.keys(examples[0]?.new ?? examples[0]?.old ?? {});
  const changed = Object.entries(columns).map(([name, count]) => `${name} (${plural(count, "row")})`);
  const total = against === null ? result.rows : result.changed + result.missing + result.added;
  return (
    <>
      {new_columns.length > 0 && <p>New columns, not compared: {new_columns.join(", ")}.</p>}
      {gone_columns.length > 0 && <p>Columns that are gone: {gone_columns.join(", ")}.</p>}
      {changed.length > 0 && <p>Changed columns: {changed.join(", ")}.</p>}
      {examples.length > 0 && (
        <>
          <p className="muted small">
            {examples.length < total ? `${examples.length} of ${total.toLocaleString("en")} rows` : "All of them"}
          </p>
          <div className="table-scroll">
            <table className="table">
              <thead>
                <tr>
                  {against !== null && <th>What</th>}
                  {names.map((name) => (
                    <th key={name}>{name}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {examples.map((example, index) => (
                  <tr key={index}>
                    {against !== null && <td className="nowrap">{what(example, version, against)}</td>}
                    {names.map((name) => (
                      <td key={name}>
                        <Value name={name} {...example} />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}

function what(example: { old: Row | null; new: Row | null }, version: number, against: number): string {
  if (example.old && example.new) return "Changed";
  return `Only in version ${example.new ? version : against}`;
}

function Value({ name, old: before, new: after }: { name: string; old: Row | null; new: Row | null }) {
  const now = cell((after ?? before)![name]);
  if (!before || !after || cell(before[name]) === now) return now;
  return (
    <>
      <del>{cell(before[name])}</del> <ins>{now}</ins>
    </>
  );
}
