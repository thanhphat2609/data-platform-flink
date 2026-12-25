import { useId } from "react";
import { api } from "../api";
import { Field, useLoad } from "./ui";

interface Props {
  value: string;
  onChange: (team: string) => void;
  hint: string;
  required?: boolean;
}

/** A team is only a name. The ones that are there are proposed, so that nobody writes one in two ways. */
export function TeamInput({ value, onChange, hint, required }: Props) {
  const list = useId();
  const { data } = useLoad(api.people);
  const teams = [...new Set(data?.map(({ team }) => team))];
  return (
    <>
      <Field label="Team" hint={hint}>
        <input
          list={list}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          maxLength={60}
          required={required}
        />
      </Field>
      <datalist id={list}>
        {teams.map((team) => (
          <option key={team} value={team} />
        ))}
      </datalist>
    </>
  );
}
