// What the platform does with the files of a table, in words.
import type { MaintenanceAction, MaintenanceRun } from "../../api";
import { plural } from "../../format";

export const WORK: Record<MaintenanceAction, { button: string; name: string; what: string }> = {
  merge: {
    button: "Merge files",
    name: "Files merged",
    what: "Many small files become a few large ones, without replaced and deleted rows. Queries get faster.",
  },
  expire: {
    button: "Remove old versions",
    name: "Old versions removed",
    what: "Each write makes a new version. The old ones go after some days, with the files that only they need.",
  },
  clean: {
    button: "Delete lost files",
    name: "Lost files deleted",
    what: "Deletes files that belong to no version, such as those of a job that was lost while it wrote.",
  },
};

/** What has changed. An empty text: nothing worth telling. */
export function result({ action, before, after, deleted_files, note }: MaintenanceRun): string {
  if (note) return note;
  if (!before || !after) return "";
  const change = (from: number, to: number, word: string) => `${plural(from, word)} → ${to.toLocaleString("en")}`;
  if (action === "merge") return change(before.files + before.delete_files, after.files + after.delete_files, "file");
  if (action === "expire") return change(before.versions, after.versions, "version");
  return deleted_files === null ? "" : plural(deleted_files, "file");
}
