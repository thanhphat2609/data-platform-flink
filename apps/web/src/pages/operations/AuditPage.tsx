import { useEffect, useState } from "react";
import { api, type AuditEvent } from "../../api";
import { ErrorBanner, Loading } from "../../components/states";
import { Field, PageHeader } from "../../components/ui";
import { exact } from "../../format";

const PAGE = 100; // as many as the API gives at once

export function AuditPage() {
  const [search, setSearch] = useState("");
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [more, setMore] = useState(false);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      api.audit(search).then(
        (found) => {
          if (!current) return; // somebody has typed on
          setEvents(found);
          setMore(found.length === PAGE);
          setError(null);
        },
        (failure) => current && setError(failure),
      );
    }, 200);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [search]);

  const older = async () => {
    try {
      const found = await api.audit(search, events!.at(-1)!.id);
      setEvents([...events!, ...found]);
      setMore(found.length === PAGE);
    } catch (failure) {
      setError(failure);
    }
  };
  return (
    <>
      <PageHeader title="Audit log" />
      <p className="lead">Who changed what. Nobody can change or delete it here.</p>
      <div className="audit-search">
        <Field label="Search">
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="A person, a job, deployed…"
          />
        </Field>
      </div>
      <ErrorBanner error={error} />
      {!events && !error && <Loading what="the audit log" />}
      {events?.length === 0 && <p className="muted">Nothing found.</p>}
      {events && events.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>When</th>
                <th>Who</th>
                <th>What</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {events.map(({ id, at, who, action, thing, detail }) => (
                <tr key={id}>
                  <td className="nowrap">{exact(at)}</td>
                  <td>{who}</td>
                  <td>
                    {action} <b>{thing}</b>
                  </td>
                  <td className="muted">{detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {more && (
        <button className="btn btn--secondary" type="button" onClick={() => void older()}>
          Show older ones
        </button>
      )}
    </>
  );
}
