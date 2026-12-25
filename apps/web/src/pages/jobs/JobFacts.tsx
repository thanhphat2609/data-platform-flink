import type { ReactNode } from "react";
import type { Job } from "../../api";
import { ago, bytes, exact } from "../../format";

function Fact({ name, title, children }: { name: string; title?: string; children: ReactNode }) {
  return (
    <div title={title}>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  );
}

/** What people ask first about a job, in one row. */
export function JobFacts({ job }: { job: Job }) {
  const { deployment, versions } = job;
  if (!deployment) return null;
  const version = versions.find(({ number }) => number === deployment.version);
  return (
    <dl className="facts">
      <Fact name="Version">{deployment.version}</Fact>
      <Fact
        name={deployment.ended_at ? "Ended" : "Started"}
        title={exact(deployment.ended_at ?? deployment.started_at)}
      >
        {ago(deployment.ended_at ?? deployment.started_at)}
      </Fact>
      <Fact name="Writes to">
        <code>{version?.output}</code>
      </Fact>
      <Fact name="Cluster">{deployment.cluster}</Fact>
      <Fact name="Parallelism">{version?.parallelism}</Fact>
      <Fact name="Last saved state" title={deployment.state_at ? exact(deployment.state_at) : undefined}>
        {deployment.state_at ? ago(deployment.state_at) : "none yet"}
        {deployment.state_bytes !== null && <span className="muted"> ({bytes(deployment.state_bytes)})</span>}
      </Fact>
    </dl>
  );
}
