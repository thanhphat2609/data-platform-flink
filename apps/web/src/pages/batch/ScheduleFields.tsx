import { useEffect, useState } from "react";
import { api, type BatchJobLine } from "../../api";
import { Field } from "../../components/ui";
import { inZone, read, WEEKDAYS, write, type Every } from "./schedule";

export interface Starts {
  cron: string | null;
  time_zone: string;
  after_id: string | null;
}
interface Props {
  value: Starts;
  others: BatchJobLine[]; // the jobs that this one can follow
  onChange: (change: Partial<Starts>) => void;
}

const ZONES = Intl.supportedValuesOf("timeZone");
const FIRST = "0 6 * * *";

/** When the job starts: by a schedule, after another job, or only by hand. */
export function ScheduleFields({ value, others, onChange }: Props) {
  const [how, setHow] = useState(value.after_id ? "after" : value.cron ? "schedule" : "hand");
  // Kept apart from the cron text: "0 6 * * *" typed by hand must not jump to "every day".
  const [schedule, setSchedule] = useState(read(value.cron ?? FIRST));
  const change = (part: Partial<typeof schedule>) => {
    const next = { ...schedule, ...part };
    if (part.every === "cron") next.cron = write(schedule);
    setSchedule(next);
    onChange({ cron: write(next) });
  };
  const choose = (chosen: string) => {
    setHow(chosen);
    onChange({ cron: chosen === "schedule" ? write(schedule) : null, after_id: null });
  };
  return (
    <>
      <div className="form-grid">
        <Field label="Starts">
          <select value={how} onChange={(event) => choose(event.target.value)}>
            <option value="schedule">By a schedule</option>
            <option value="after">After another job</option>
            <option value="hand">Only by hand</option>
          </select>
        </Field>
        {how === "after" && (
          <Field label="Job before it" hint="Starts when that job succeeded, for the same period">
            <select
              value={value.after_id ?? ""}
              onChange={(event) => onChange({ after_id: event.target.value || null })}
              required
            >
              <option value="">Choose a job</option>
              {others.map(({ id, name }) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </Field>
        )}
        {how === "schedule" && (
          <>
            <Field label="Every">
              <select value={schedule.every} onChange={(event) => change({ every: event.target.value as Every })}>
                <option value="hour">Hour</option>
                <option value="day">Day</option>
                <option value="week">Week</option>
                <option value="cron">Other (cron)</option>
              </select>
            </Field>
            {schedule.every === "week" && (
              <Field label="On">
                <select value={schedule.weekday} onChange={(event) => change({ weekday: Number(event.target.value) })}>
                  {WEEKDAYS.map((day, index) => (
                    <option key={day} value={index}>
                      {day}
                    </option>
                  ))}
                </select>
              </Field>
            )}
            {(schedule.every === "day" || schedule.every === "week") && (
              <Field label="At">
                <input
                  type="time"
                  value={schedule.time}
                  onChange={(event) => event.target.value && change({ time: event.target.value })}
                  required
                />
              </Field>
            )}
            {schedule.every === "hour" && (
              <Field label="At minute">
                <input
                  type="number"
                  min={0}
                  max={59}
                  value={Number(schedule.time.slice(3))}
                  onChange={(event) => change({ time: `00:${event.target.value.padStart(2, "0")}` })}
                  required
                />
              </Field>
            )}
            {schedule.every === "cron" && (
              <Field label="Cron" hint="Minute, hour, day, month, weekday">
                <input
                  className="mono"
                  value={schedule.cron}
                  onChange={(event) => change({ cron: event.target.value })}
                  required
                />
              </Field>
            )}
          </>
        )}
        <Field label="Time zone" hint="Of the schedule, and of the period in the SQL">
          <select value={value.time_zone} onChange={(event) => onChange({ time_zone: event.target.value })}>
            {!ZONES.includes(value.time_zone) && <option>{value.time_zone}</option>}
            {ZONES.map((zone) => (
              <option key={zone}>{zone}</option>
            ))}
          </select>
        </Field>
      </div>
      {how === "schedule" && value.cron && <NextTimes cron={value.cron} zone={value.time_zone} />}
    </>
  );
}

/** What the schedule means: its next three times, or what is wrong with it. */
function NextTimes({ cron, zone }: { cron: string; zone: string }) {
  const [text, setText] = useState("");
  useEffect(() => {
    let stale = false;
    const timer = setTimeout(() => {
      api
        .nextTimes(cron, zone)
        .then((times) => `Next: ${times.map((time) => inZone(time, zone)).join("; ")}`)
        .catch((error: Error) => error.message)
        .then((found) => stale || setText(found));
    }, 300);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [cron, zone]);
  return (
    <p className="muted small" role="status">
      {text}
    </p>
  );
}
