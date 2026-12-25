import { Download, Rows3 } from "lucide-react";
import type { Query } from "../../api";
import { Empty, ErrorBanner } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { cell, duration, plural } from "../../format";
import { downloadCsv } from "./csv";

const NUMBER = /^(TINYINT|SMALLINT|INTEGER|BIGINT|FLOAT|DOUBLE|DECIMAL)/;

function RowTable({ query }: { query: Query }) {
  const kinds = query.columns.map((column) => (NUMBER.test(column.type) ? "number" : undefined));
  return (
    <div className="grid" tabIndex={0} role="region" aria-label="Rows">
      <table>
        <thead>
          <tr>
            {query.columns.map((column, index) => (
              <th key={index} className={kinds[index]} title={column.type}>
                {column.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {query.rows.map((row, index) => (
            <tr key={index}>
              {row.map((value, place) => (
                <td key={place} className={kinds[place]}>
                  {value === null ? <span className="muted">null</span> : cell(value)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** What the person sees while there is no row. */
function waiting(query: Query): string {
  if (query.status === "starting") return "Flink is starting the query. This takes some seconds.";
  if (query.status === "running") return "The query runs. No row has come yet.";
  return "The query gave no rows. Try to read from an older time.";
}

export function Results({ query, error }: { query: Query | null; error: unknown }) {
  if (!query)
    return (
      <section className="results" aria-label="Results">
        <ErrorBanner error={error} />
        {!error && (
          <Empty icon={Rows3} title="Rows show up here">
            Run the query. While it runs, the rows follow the stream.
          </Empty>
        )}
      </section>
    );
  const failed = query.error?.line ? `Line ${query.error.line}: ${query.error.message}` : query.error?.message;
  return (
    <section className="results" aria-label="Results">
      <div className="results__bar" role="status">
        <StatusBadge status={query.status} />
        <span>{plural(query.rows.length, "row")}</span>
        {query.changes > query.rows.length && <span className="muted">{plural(query.changes, "change")}</span>}
        <span className="muted">{duration(query.started_at, query.ended_at)}</span>
        {!failed && <span className="muted">{query.note}</span>}
        {query.rows.length > 0 && (
          <button className="btn btn--ghost results__download" type="button" onClick={() => downloadCsv(query)}>
            <Download size={14} aria-hidden="true" />
            CSV
          </button>
        )}
      </div>
      <ErrorBanner error={error ?? failed} />
      {query.rows.length > 0 ? (
        <RowTable query={query} />
      ) : (
        !failed && <p className="muted results__wait">{waiting(query)}</p>
      )}
    </section>
  );
}
