import { Check, ClipboardCheck, Undo2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, type Review } from "../../api";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { Field, PageHeader, useLoad } from "../../components/ui";
import { ago, exact } from "../../format";
import { diff } from "./diff";

const SIGN = { same: " ", added: "+", removed: "-" };

export function ReviewsPage() {
  const { data, error, reload } = useLoad(api.reviews, 15_000);
  return (
    <>
      <PageHeader title="Reviews" />
      <p className="lead">
        What an editor saves runs only after you have approved it. A streaming job is then deployed by its team; a batch
        job uses the new version from its next run.
      </p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="reviews" />}
      {data?.length === 0 && (
        <Empty icon={ClipboardCheck} title="Nothing waits for you">
          New versions of jobs are shown here.
        </Empty>
      )}
      {data?.map((review) => (
        <ReviewCard key={`${review.job_id} ${review.number}`} review={review} onDone={reload} />
      ))}
    </>
  );
}

function ReviewCard({ review, onDone }: { review: Review; onDone: () => Promise<void> }) {
  const { kind, job_id, job_name, team, number, note, created_by, created_at, before, after, tested } = review;
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<unknown>(null);
  const decide = (approve: boolean) => api.decide(review, approve, answer).then(onDone, setError);
  const sendBack = (event: FormEvent) => {
    event.preventDefault();
    void decide(false);
  };
  return (
    <article className="panel review" aria-label={`${job_name}, version ${number}`}>
      <h2>
        <Link to={kind === "job" ? `/jobs/${job_id}` : `/batch/${job_id}`}>{job_name}</Link>
        <span className="muted">
          version {number} of a {kind === "job" ? "streaming" : "batch"} job
        </span>
      </h2>
      <p className="muted small" title={exact(created_at)}>
        {created_by}, {team}, {ago(created_at)}
        {before ? ". Compared with the version that was approved last" : ". The first version"}
      </p>
      {note && <p>{note}</p>}
      {kind === "job" && <p className="small">{tested ? `Its last test: ${tested}.` : "It has not been tested."}</p>}
      <pre className="diff">
        {diff(before, after).map(({ text, change }, index) => (
          <span key={index} className={`diff__line diff__line--${change}`}>
            {SIGN[change]} {text}
          </span>
        ))}
      </pre>
      <ErrorBanner error={error} />
      <form className="review__answer" onSubmit={sendBack}>
        <Field label="Comment">
          <input value={answer} onChange={(event) => setAnswer(event.target.value)} maxLength={1000} required />
        </Field>
        <button className="btn btn--secondary" type="submit" title="The comment says what should be different">
          <Undo2 size={14} aria-hidden="true" />
          Send back
        </button>
        <button className="btn btn--primary" type="button" onClick={() => void decide(true)}>
          <Check size={14} aria-hidden="true" />
          Approve
        </button>
      </form>
    </article>
  );
}
