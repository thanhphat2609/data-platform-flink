// Copies into the lake. Dates are ISO texts.
import type { JobLine } from "./types";

/** Something in the source that is not as it was when the copy was made. */
export interface SourceChange {
  text: string;
  breaks: boolean; // the copy is paused. Else it is a new column
  type: string | null; // in the lake, once it is accepted. null: the column is left out
}
export interface Ingestion {
  job: JobLine;
  source: string;
  connection: string | null; // null: Kafka
  table: string;
  changes: SourceChange[];
}
