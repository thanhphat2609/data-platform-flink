import type { FunctionVersion } from "../../api";
import { ago, exact } from "../../format";

export function FunctionVersions({ versions }: { versions: FunctionVersion[] }) {
  return (
    <section aria-label="Versions">
      <h2>Versions</h2>
      {versions.map(({ number, code, created_at, created_by }) => (
        <details key={number}>
          <summary>
            Version {number}{" "}
            <span className="muted small" title={exact(created_at)}>
              {ago(created_at)} by {created_by}
            </span>
          </summary>
          <pre className="messages">{code}</pre>
        </details>
      ))}
    </section>
  );
}
