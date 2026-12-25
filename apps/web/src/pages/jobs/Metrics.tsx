import { useState } from "react";
import { api } from "../../api";
import { LineChart } from "../../components/LineChart";
import { ErrorBanner, Loading } from "../../components/states";
import { useLoad } from "../../components/ui";
import { SizeAdvice } from "./SizeAdvice";

const RANGES = [
  { hours: 1, label: "Last hour" },
  { hours: 24, label: "Last day" },
  { hours: 168, label: "Last week" },
];

/** How fast the job is, how far behind, and how busy. */
export function Metrics({ job, mine }: { job: string; mine: boolean }) {
  const [hours, setHours] = useState(1);
  return (
    <>
      <SizeAdvice job={job} mine={mine} />
      <div className="range" role="group" aria-label="Time">
        {RANGES.map((range) => (
          <button
            key={range.hours}
            className="range__choice"
            type="button"
            aria-pressed={range.hours === hours}
            onClick={() => setHours(range.hours)}
          >
            {range.label}
          </button>
        ))}
      </div>
      <Charts key={hours} job={job} hours={hours} />
    </>
  );
}

function Charts({ job, hours }: { job: string; hours: number }) {
  const [load] = useState(() => () => api.samples(job, hours));
  const { data, error, reload } = useLoad(load, 30_000);
  if (!data)
    return error ? <ErrorBanner error={error} onRetry={() => void reload()} /> : <Loading what="the numbers" />;
  if (!data.length)
    return <p className="muted">No numbers in this time. The first ones come a minute or two after a job starts.</p>;
  return (
    <div className="charts">
      <LineChart
        title="Rows per second"
        hours={hours}
        rows={data}
        series={[
          { key: "read_per_second", name: "Read" },
          { key: "written_per_second", name: "Written" },
        ]}
      />
      <LineChart
        title="Messages that wait"
        hint="Already in Kafka, not yet read. When it grows, the job is too slow"
        hours={hours}
        rows={data}
        series={[{ key: "waiting", name: "Waiting" }]}
      />
      <LineChart
        title="Busy"
        hint="Of the busiest part of the job. Near 100 %, it needs a higher parallelism"
        unit=" %"
        max={100}
        hours={hours}
        rows={data}
        series={[{ key: "busy_percent", name: "Busy" }]}
      />
    </div>
  );
}
