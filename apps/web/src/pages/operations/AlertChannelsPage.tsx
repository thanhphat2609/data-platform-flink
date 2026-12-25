import { Bell, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, type AlertChannel } from "../../api";
import { ConfirmDelete } from "../../components/ConfirmDelete";
import { Dialog } from "../../components/Dialog";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { TeamInput } from "../../components/TeamInput";
import { Field, PageHeader, useLoad } from "../../components/ui";

export function AlertChannelsPage() {
  const { data, error, reload } = useLoad(api.alertChannels);
  const [adding, setAdding] = useState(false);
  const [deleting, setDeleting] = useState<AlertChannel | null>(null);
  const add = (
    <button className="btn btn--primary" type="button" onClick={() => setAdding(true)}>
      <Plus size={14} aria-hidden="true" />
      Add a channel
    </button>
  );
  return (
    <>
      <PageHeader title="Alert channels">{data && data.length > 0 && add}</PageHeader>
      <p className="lead">
        When a job fails, cannot start again, or a new version is taken back, a message is sent to the channels of its
        team.
      </p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="channels" />}
      {data?.length === 0 && (
        <Empty icon={Bell} title="No channels yet" action={add}>
          Make an incoming webhook in Slack, or in any chat that takes {`{"text": "…"}`}, and paste its address here.
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Gets the alerts of</th>
                <th>Added by</th>
                <th>
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.map((channel) => (
                <tr key={channel.id}>
                  <td>{channel.name}</td>
                  <td>{channel.team ?? "All teams"}</td>
                  <td className="muted">{channel.created_by}</td>
                  <td className="cell-actions">
                    <button
                      className="btn btn--icon"
                      type="button"
                      aria-label={`Delete ${channel.name}`}
                      title="Delete"
                      onClick={() => setDeleting(channel)}
                    >
                      <Trash2 size={14} aria-hidden="true" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {adding && (
        <ChannelDialog
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false);
            void reload();
          }}
        />
      )}
      {deleting && (
        <ConfirmDelete
          what={deleting.name}
          onDelete={() => api.deleteAlertChannel(deleting.id).then(reload)}
          onClose={() => setDeleting(null)}
        >
          It gets no more alerts. They are still shown under Operations.
        </ConfirmDelete>
      )}
    </>
  );
}

function ChannelDialog({ onSaved, onClose }: { onSaved: () => void; onClose: () => void }) {
  const [name, setName] = useState("");
  const [team, setTeam] = useState("");
  const [url, setUrl] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    api
      .addAlertChannel({ name, team: team || null, url })
      .then(onSaved, setError)
      .finally(() => setSaving(false));
  };
  return (
    <Dialog label="Add a channel" onClose={onClose}>
      <form className="dialog__body" onSubmit={submit}>
        <h2>Add a channel</h2>
        <div className="form-grid">
          <Field label="Name">
            <input value={name} onChange={(event) => setName(event.target.value)} maxLength={100} required />
          </Field>
          <TeamInput value={team} onChange={setTeam} hint="Empty: the alerts of all teams" />
        </div>
        <Field label="Webhook address" hint="Stored locked, and never shown again: who knows it can write there">
          <input type="url" value={url} onChange={(event) => setUrl(event.target.value)} autoComplete="off" required />
        </Field>
        <ErrorBanner error={error} />
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--primary" type="submit" disabled={saving}>
            {saving ? "Sending a message…" : "Try and save"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
