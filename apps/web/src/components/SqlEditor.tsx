// A CodeMirror editor for SQL: names of tables and columns while typing, and errors under the words they are about.
import { sql, StandardSQL } from "@codemirror/lang-sql";
import { linter, type Diagnostic } from "@codemirror/lint";
import { Compartment, EditorState, Prec, type Text } from "@codemirror/state";
import { EditorView, keymap } from "@codemirror/view";
import { basicSetup } from "codemirror";
import { useEffect, useRef, type MutableRefObject } from "react";
import type { Problem } from "../api";
import { editorTheme } from "./editorTheme";

const CHECK_AFTER_MS = 700; // after the last key

interface Props {
  label: string;
  initial: string;
  names: Record<string, string[]>; // columns of each table
  onChange: (sql: string) => void;
  onRun: () => void;
  check: (sql: string) => Promise<Problem | null>;
  view: MutableRefObject<EditorView | null>; // lets the page read the selection and add text
}

/** The word at the place that Flink names; the whole text when it names none. */
function range(doc: Text, problem: Problem): { from: number; to: number } {
  if (!problem.line || problem.line > doc.lines) return { from: 0, to: doc.length };
  const line = doc.line(problem.line);
  const from = Math.min(line.from + (problem.column ?? 1) - 1, line.to);
  const word = /^[\w`.]+/.exec(doc.sliceString(from, line.to));
  return { from, to: from + (word?.[0].length ?? Math.min(1, line.to - from)) };
}

const language = (names: Props["names"]) => sql({ dialect: StandardSQL, schema: names, upperCaseKeywords: true });

/** Give it a new `key` to open another text. */
export function SqlEditor({ label, initial, names, onChange, onRun, check, view }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const schema = useRef(new Compartment());
  const latest = useRef({ onChange, onRun, check });
  latest.current = { onChange, onRun, check };

  useEffect(() => {
    const problems = async ({ state }: EditorView): Promise<Diagnostic[]> => {
      if (!state.doc.toString().trim()) return [];
      const problem = await latest.current.check(state.doc.toString()).catch(() => null);
      return problem ? [{ ...range(state.doc, problem), severity: "error", message: problem.message }] : [];
    };
    const editor = new EditorView({
      parent: host.current!,
      state: EditorState.create({
        doc: initial,
        extensions: [
          Prec.highest(keymap.of([{ key: "Mod-Enter", run: () => (latest.current.onRun(), true) }])),
          basicSetup,
          editorTheme,
          schema.current.of(language(names)),
          linter(problems, { delay: CHECK_AFTER_MS }),
          EditorView.contentAttributes.of({ "aria-label": label }),
          EditorView.updateListener.of((update) => {
            if (update.docChanged) latest.current.onChange(update.state.doc.toString());
          }),
        ],
      }),
    });
    view.current = editor;
    return () => {
      view.current = null;
      editor.destroy();
    };
    // Built once for each `key`. The effect below follows the tables.
  }, []);

  useEffect(() => {
    view.current?.dispatch({ effects: schema.current.reconfigure(language(names)) });
  }, [names, view]);

  return <div className="sql-editor" ref={host} />;
}
