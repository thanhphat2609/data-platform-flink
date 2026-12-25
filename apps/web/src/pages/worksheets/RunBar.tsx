import { Play, Server, Square, Workflow } from "lucide-react";
import { api, type ReadFrom } from "../../api";
import { useMay } from "../../auth";
import { ReadFromSelect } from "../../components/ReadFromSelect";
import { useLoad } from "../../components/ui";
import { plural } from "../../format";

const MOD = /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘" : "Ctrl";

function ClusterChip() {
  const { data, error } = useLoad(api.liveCluster, 3000);
  if (!data && !error) return null;
  const text = data ? `${data.free_slots} of ${data.slots} slots free` : "Cluster does not answer";
  const title = data ? `Live cluster: ${plural(data.workers, "worker")}. Each running query needs a slot.` : undefined;
  return (
    <span className="muted small run-bar__cluster" title={title}>
      <Server size={14} aria-hidden="true" />
      {text}
    </span>
  );
}

interface Props {
  from: ReadFrom;
  onFrom: (from: ReadFrom) => void;
  active: boolean;
  busy: boolean;
  selected: boolean;
  onRun: () => void;
  onStop: () => void;
  onSaveAsJob: () => void;
}

export function RunBar({ from, onFrom, active, busy, selected, onRun, onStop, onSaveAsJob }: Props) {
  const { build } = useMay();
  return (
    <div className="run-bar">
      <button className="btn btn--primary" type="button" disabled={busy} title={`${MOD} + Enter`} onClick={onRun}>
        <Play size={14} aria-hidden="true" />
        {selected ? "Run selection" : "Run"}
      </button>
      <button className="btn btn--secondary" type="button" disabled={!active || busy} onClick={onStop}>
        <Square size={14} aria-hidden="true" />
        Stop
      </button>
      <ReadFromSelect label="Read from" value={from} onChange={onFrom} />
      {build && (
        <button className="btn btn--ghost" type="button" onClick={onSaveAsJob}>
          <Workflow size={14} aria-hidden="true" />
          Save as job
        </button>
      )}
      <ClusterChip />
    </div>
  );
}
