// One job, asked for again every two seconds, and what can be done with it.
import { useState } from "react";
import { api, type DeployInput, type Job } from "../../api";
import { useLoad } from "../../components/ui";

const ACTIVE = new Set(["starting", "running", "restarting", "stopping"]);

export function useJob(id: string) {
  const [load] = useState(() => () => api.job(id));
  const { data: job, error, reload } = useLoad(load, 2000);
  const [failure, setFailure] = useState<unknown>(null);

  const act = async (action: () => Promise<Job>) => {
    setFailure(null);
    try {
      await action();
      await reload();
    } catch (problem) {
      setFailure(problem);
    }
  };

  return {
    job,
    error,
    reload,
    failure,
    active: job?.deployment ? ACTIVE.has(job.deployment.status) : false,
    deploy: (input: DeployInput) => act(() => api.deployJob(id, input)),
    stop: () => act(() => api.stopJob(id)),
  };
}
