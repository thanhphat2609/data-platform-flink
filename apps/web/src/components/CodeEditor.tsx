// A CodeMirror editor for SQL and Python. SQL gets the names of tables, columns and functions while typing. Errors show
// under the words they are about.
import { completeFromList } from "@codemirror/autocomplete";
import { indentWithTab } from "@codemirror/commands";
import { python } from "@codemirror/lang-python";
import { sql, StandardSQL } from "@codemirror/lang-sql";
import { indentUnit } from "@codemirror/language";
import { linter, type Diagnostic } from "@codemirror/lint";
import { Compartment, EditorState, Prec, type Text } from "@codemirror/state";
import { EditorView, keymap } from "@codemirror/view";
import { basicSetup } from "codemirror";
import { useEffect, useRef, type MutableRefObject } from "react";
import type { FunctionLine, Problem } from "../api";
import { editorTheme } from "./editorTheme";

const CHECK_AFTER_MS = { sql: 700, python: 1500 }; // after the last key. Python is slower to check

export interface Names {
  tables: Record<string, string[]>; // columns of each table
  functions: FunctionLine[];
}
interface Props {
  label: string;
  initial: string;
  names?: Names; // for SQL. Without them, it is an editor for Python
  onChange: (text: string) => void;
  onRun?: () => void;
  check?: (text: string) => Promise<Problem | null>;
  view?: MutableRefObject<EditorView | null>; // lets the page read the selection and add text
}

/** The word at the place that Flink names; the whole text when it names none. */
function range(doc: Text, problem: Problem): { from: number; to: number } {
  if (!problem.line || problem.line > doc.lines) return { from: 0, to: doc.length };
  const line = doc.line(problem.line);
  const from = Math.min(line.from + (problem.column ?? 1) - 1, line.to);
  const word = /^[\w`.]+/.exec(doc.sliceString(from, line.to));
  return { from, to: from + (word?.[0].length ?? Math.min(1, line.to - from)) };
}

const PYTHON = [python(), indentUnit.of("    "), keymap.of([indentWithTab])];

const language = (names?: Names) =>
  names
    ? [
        sql({ dialect: StandardSQL, schema: names.tables, upperCaseKeywords: true }),
        StandardSQL.language.data.of({
          autocomplete: completeFromList(
            names.functions.map(({ name, description }) => ({ label: name, type: "function", detail: description })),
          ),
        }),
      ]
    : PYTHON;

/** Give it a new `key` to open another text. */
export function CodeEditor({ label, initial, names, onChange, onRun, check, view }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const own = useRef<EditorView | null>(null);
  const schema = useRef(new Compartment());
  const latest = useRef({ onChange, onRun, check });
  latest.current = { onChange, onRun, check };

  useEffect(() => {
    const problems = async ({ state }: EditorView): Promise<Diagnostic[]> => {
      const { check } = latest.current;
      if (!check || !state.doc.toString().trim()) return [];
      const problem = await check(state.doc.toString()).catch(() => null);
      return problem ? [{ ...range(state.doc, problem), severity: "error", message: problem.message }] : [];
    };
    const editor = new EditorView({
      parent: host.current!,
      state: EditorState.create({
        doc: initial,
        extensions: [
          Prec.highest(keymap.of([{ key: "Mod-Enter", run: () => (latest.current.onRun?.(), true) }])),
          basicSetup,
          editorTheme,
          schema.current.of(language(names)),
          linter(problems, { delay: CHECK_AFTER_MS[names ? "sql" : "python"] }),
          EditorView.contentAttributes.of({ "aria-label": label }),
          EditorView.updateListener.of((update) => {
            if (update.docChanged) latest.current.onChange(update.state.doc.toString());
          }),
        ],
      }),
    });
    own.current = editor;
    if (view) view.current = editor;
    return () => {
      own.current = null;
      if (view) view.current = null;
      editor.destroy();
    };
    // Built once for each `key`. The effect below follows the tables.
  }, []);

  useEffect(() => {
    own.current?.dispatch({ effects: schema.current.reconfigure(language(names)) });
  }, [names]);

  return <div className="code-editor" ref={host} />;
}
