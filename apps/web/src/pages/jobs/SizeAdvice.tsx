import { Gauge } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../../api";
import { useLoad } from "../../components/ui";

/** Is the job too small or too large? Nothing is shown when it does not run. */
export function SizeAdvice({ job, mine }: { job: string; mine: boolean }) {
  const { data } = useLoad(api.advice, 60_000);
  const advice = data?.find(({ job_id }) => job_id === job);
  if (!advice) return null;
  return (
    <p className="size-advice">
      <Gauge size={16} aria-hidden="true" />
      <span>
        {advice.text}.{advice.better && ` Its parallelism is ${advice.parallelism}. ${advice.better} would fit better.`}
      </span>
      {mine && advice.better && (
        <Link to={`/jobs/${job}/edit?parallelism=${advice.better}`}>New version with {advice.better}</Link>
      )}
    </p>
  );
}
