import { Play, Server, Square } from "lucide-react";
import { api, type ReadFrom } from "../../api";
import { useLoad } from "../../components/ui";
import { plural } from "../../format";

const FROM: { value: ReadFrom; label: string }[] = [
  { value: "earliest", label: "the oldest message" },
  { value: "24h", label: "24 hours ago" },
  { value: "1h", label: "1 hour ago" },
  { value: "15m", label: "15 minutes ago" },
  { value: "latest", label: "now: only new messages" },
];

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
}

export function RunBar({ from, onFrom, active, busy, selected, onRun, onStop }: Props) {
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
      <label className="run-bar__from">
        Read from
        <select value={from} onChange={(event) => onFrom(event.target.value as ReadFrom)}>
          {FROM.map(({ value, label }) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <ClusterChip />
    </div>
  );
}
