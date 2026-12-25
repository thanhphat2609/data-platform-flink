import { useState } from "react";
import { api, type DeployInput, type Job, type ReadFrom } from "../../api";
import { Dialog } from "../../components/Dialog";
import { ReadFromSelect } from "../../components/ReadFromSelect";
import { Field, useLoad } from "../../components/ui";
import { exact } from "../../format";

interface Props {
  job: Job;
  version: number;
  active: boolean;
  onDeploy: (input: DeployInput) => void;
  onClose: () => void;
}

export function DeployDialog({ job, version: first, active, onDeploy, onClose }: Props) {
  const saved = job.deployments.filter((one) => one.state_at);
  const [version, setVersion] = useState(first);
  const [keep, setKeep] = useState(saved.length > 0);
  const [stateOf, setStateOf] = useState(saved[0]?.id);
  const [from, setFrom] = useState<ReadFrom>("earliest");
  const trials = useLoad(() => api.trials(job.id));
  const last = trials.data?.find((trial) => trial.version === version);
  const deploy = () =>
    onDeploy(keep ? { version, start: "state", state_of: stateOf } : { version, start: from, state_of: undefined });
  return (
    <Dialog label={`Deploy ${job.name}`} onClose={onClose}>
      <div className="dialog__body">
        <h2>Deploy {job.name}</h2>
        <Field label="Version">
          <select value={version} onChange={(event) => setVersion(Number(event.target.value))}>
            {job.versions
              .filter(({ review }) => review === "approved")
              .map(({ number, note }) => (
                <option key={number} value={number}>
                  {number}
                  {note && `: ${note}`}
                </option>
              ))}
          </select>
        </Field>
        {trials.data && (
          <p className="small">{last ? `Its last test: ${last.words}.` : "This version has not been tested."}</p>
        )}
        <fieldset className="choices">
          <legend>Start</legend>
          <label>
            <input type="radio" name="start" checked={keep} disabled={!saved.length} onChange={() => setKeep(true)} />
            <span>
              Go on from saved state
              <span className="muted small">
                {saved.length ? "Counts and sums go on where they were" : "There is none yet"}
              </span>
            </span>
          </label>
          {keep && (
            <select aria-label="Saved state" value={stateOf} onChange={(event) => setStateOf(event.target.value)}>
              {saved.map((one, index) => (
                <option key={one.id} value={one.id}>
                  {index === 0 && active
                    ? `Version ${one.version}, saved when it is stopped now`
                    : `Version ${one.version}, saved ${exact(one.state_at!)}`}
                </option>
              ))}
            </select>
          )}
          <label>
            <input type="radio" name="start" checked={!keep} onChange={() => setKeep(false)} />
            <span>
              Start without state
              <span className="muted small">Counts and sums start again from zero</span>
            </span>
          </label>
          {!keep && <ReadFromSelect label="Read from" value={from} onChange={setFrom} />}
        </fieldset>
        {active && (
          <p className="small">
            Version {job.deployment!.version} runs now. Its state is saved and it is stopped. If version {version} is
            not healthy after that, version {job.deployment!.version} is started again.
          </p>
        )}
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--primary" type="button" onClick={deploy}>
            Deploy version {version}
          </button>
        </div>
      </div>
    </Dialog>
  );
}
