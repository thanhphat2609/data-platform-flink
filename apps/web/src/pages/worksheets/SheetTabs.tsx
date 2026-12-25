import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { NavLink } from "react-router-dom";
import type { Worksheet } from "../../api";
import { ConfirmDelete } from "../../components/ConfirmDelete";

interface Props {
  sheets: Worksheet[];
  current: Worksheet;
  saved: boolean;
  onNew: () => void;
  onRename: (name: string) => Promise<void>;
  onDelete: () => Promise<void>;
}

/** The person's worksheets as tabs. The open one can be renamed and deleted. */
export function SheetTabs({ sheets, current, saved, onNew, onRename, onDelete }: Props) {
  const [renaming, setRenaming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const rename = (name: string) => {
    setRenaming(false);
    if (name.trim() && name !== current.name) void onRename(name.trim());
  };
  return (
    <div className="tabs">
      <nav className="tabs__list" aria-label="Worksheets">
        {sheets.map((sheet) =>
          renaming && sheet.id === current.id ? (
            <input
              key={sheet.id}
              autoFocus
              aria-label="Name of the worksheet"
              defaultValue={sheet.name}
              maxLength={100}
              onFocus={(event) => event.target.select()}
              onBlur={(event) => rename(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") event.currentTarget.blur();
                if (event.key === "Escape") setRenaming(false);
              }}
            />
          ) : (
            <NavLink key={sheet.id} to={`/worksheets/${sheet.id}`} className="tabs__tab">
              {sheet.name}
            </NavLink>
          ),
        )}
        <button
          className="btn btn--icon"
          type="button"
          aria-label="New worksheet"
          title="New worksheet"
          onClick={onNew}
        >
          <Plus size={16} aria-hidden="true" />
        </button>
      </nav>
      <span className="muted small" role="status">
        {saved ? "Saved" : "Saving…"}
      </span>
      <button
        className="btn btn--icon"
        type="button"
        aria-label={`Rename ${current.name}`}
        title="Rename"
        onClick={() => setRenaming(true)}
      >
        <Pencil size={14} aria-hidden="true" />
      </button>
      <button
        className="btn btn--icon"
        type="button"
        aria-label={`Delete ${current.name}`}
        title="Delete"
        onClick={() => setDeleting(true)}
      >
        <Trash2 size={14} aria-hidden="true" />
      </button>
      {deleting && (
        <ConfirmDelete what={current.name} onDelete={onDelete} onClose={() => setDeleting(false)}>
          The SQL in this worksheet is gone after that. Tables and other worksheets stay.
        </ConfirmDelete>
      )}
    </div>
  );
}
