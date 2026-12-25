import { CheckCircle2 } from "lucide-react";
import { Link } from "react-router-dom";
import { api, type JobAdvice } from "../../api";
import { ErrorBanner } from "../../components/states";
import { useLoad } from "../../components/ui";

const SHORT: Record<JobAdvice["kind"], string> = {
  wait: "",
  fine: "",
  more: "Too small",
  fewer: "Too large",
  look: "Look at it",
};

/** Running jobs that need another size. */
export function JobSizes() {
  const { data, error } = useLoad(api.advice, 60_000);
  const found = data?.filter(({ kind }) => SHORT[kind]);
  return (
    <>
      <h2>Size of jobs</h2>
      <ErrorBanner error={error} />
      {found?.length === 0 && (
        <p className="all-well">
          <CheckCircle2 size={16} aria-hidden="true" />
          No running job needs another size.
        </p>
      )}
      {found && found.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Size</th>
                <th>Job</th>
                <th>Team</th>
                <th>Why</th>
                <th>Parallelism</th>
              </tr>
            </thead>
            <tbody>
              {found.map(({ job_id, name, team, kind, text, parallelism, better }) => (
                <tr key={job_id}>
                  <td className="nowrap">{SHORT[kind]}</td>
                  <td>
                    <Link to={`/jobs/${job_id}`}>{name}</Link>
                  </td>
                  <td className="nowrap">{team}</td>
                  <td>{text}</td>
                  <td className="nowrap">{better ? `${parallelism}, better ${better}` : parallelism}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
