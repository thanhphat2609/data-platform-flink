import { useState } from "react";
import { api } from "../../api";
import { ErrorBanner, Loading } from "../../components/states";
import { useLoad } from "../../components/ui";

const PROBLEM = /^\S+ \S+ (WARN|ERROR)/;

/** The newest lines from all workers that run the job. */
export function JobLog({ id }: { id: string }) {
  const [load] = useState(() => () => api.jobLog(id));
  const { data, error, reload } = useLoad(load, 5000);
  const [onlyProblems, setOnlyProblems] = useState(false);
  const lines = data?.lines.filter((line) => !onlyProblems || PROBLEM.test(line)) ?? [];
  return (
    <>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="the log" />}
      {data && (
        <>
          <label className="job-log__filter">
            <input type="checkbox" checked={onlyProblems} onChange={(event) => setOnlyProblems(event.target.checked)} />
            Only warnings and errors
          </label>
          {lines.length > 0 ? (
            <pre className="job-log" tabIndex={0} aria-label="Log">
              {lines.map((line, index) => (
                <div key={index} className={PROBLEM.test(line) ? "job-log__problem" : undefined}>
                  {line}
                </div>
              ))}
            </pre>
          ) : (
            <p className="muted">{data.lines.length ? "No warnings and no errors." : "No lines yet."}</p>
          )}
        </>
      )}
    </>
  );
}
