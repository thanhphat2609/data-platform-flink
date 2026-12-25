import type { EditorView } from "@codemirror/view";
import { SquareTerminal } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { api, type ReadFrom } from "../../api";
import { CodeEditor } from "../../components/CodeEditor";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { useLoad } from "../../components/ui";
import { Results } from "./Results";
import { RunBar } from "./RunBar";
import { SheetTabs } from "./SheetTabs";
import { TableTree } from "./TableTree";
import { useQuery } from "./useQuery";
import { useWorksheets } from "./useWorksheets";

const LAST = "dpf.worksheet";
const check = (sql: string) => api.check(sql).then((answer) => answer.problem);

export function WorksheetsPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const tables = useLoad(api.tables);
  const { sheets, error, retry, saved, edit, create, rename, remove } = useWorksheets();
  const query = useQuery();
  const editor = useRef<EditorView | null>(null);
  const [from, setFrom] = useState<ReadFrom>("earliest");
  const [selected, setSelected] = useState(false);
  const names = useMemo(
    () => ({
      tables: Object.fromEntries((tables.data ?? []).map((t) => [t.name, t.columns.map((column) => column.name)])),
      functions: [], // they run in jobs only
    }),
    [tables.data],
  );

  if (!sheets) return error ? <ErrorBanner error={error} onRetry={retry} /> : <Loading what="your worksheets" />;

  const current = sheets.find((sheet) => sheet.id === id);
  if (!current && sheets.length) {
    const last = sheets.find((sheet) => sheet.id === localStorage.getItem(LAST)) ?? sheets[0];
    return <Navigate to={`/worksheets/${last.id}`} replace />;
  }
  if (current) localStorage.setItem(LAST, current.id);

  const open = async (sql = "") => navigate(`/worksheets/${(await create(sql)).id}`);

  const insert = (text: string) => {
    editor.current?.dispatch(editor.current.state.replaceSelection(text));
    editor.current?.focus();
  };

  const queryTable = (table: string) => {
    const sql = `SELECT *\nFROM ${table}\nLIMIT 100`;
    // An empty worksheet is used; one with SQL in it is never written over.
    if (current && !current.sql.trim()) insert(sql);
    else void open(sql);
  };

  const run = () => {
    const state = editor.current?.state;
    if (!state) return;
    const { from: start, to: end } = state.selection.main;
    void query.run(start === end ? state.doc.toString() : state.sliceDoc(start, end), from);
  };

  const readSelection = () => {
    const range = editor.current?.state.selection.main;
    setSelected(range !== undefined && !range.empty);
  };

  return (
    <div className="worksheets">
      <TableTree tables={tables.data ?? []} onInsert={insert} onQuery={queryTable} />
      <div className="worksheets__work">
        <ErrorBanner error={error ?? tables.error} onRetry={error ? retry : () => void tables.reload()} />
        {current ? (
          <>
            <SheetTabs
              sheets={sheets}
              current={current}
              saved={saved}
              onNew={() => void open()}
              onRename={(name) => rename(current.id, name)}
              onDelete={() => remove(current.id)}
            />
            <div className="worksheets__editor" onKeyUp={readSelection} onMouseUp={readSelection}>
              <CodeEditor
                key={current.id}
                label={`SQL of ${current.name}`}
                initial={current.sql}
                names={names}
                onChange={(sql) => edit(current.id, sql)}
                onRun={run}
                check={check}
                view={editor}
              />
            </div>
            <RunBar
              from={from}
              onFrom={setFrom}
              active={query.active}
              busy={query.busy}
              selected={selected}
              onRun={run}
              onStop={() => void query.stop()}
              onSaveAsJob={() => navigate("/jobs/new", { state: { sql: current.sql } })}
            />
            <Results query={query.query} error={query.error} />
          </>
        ) : (
          <Empty
            icon={SquareTerminal}
            title="Ask your streams a question"
            action={
              <button className="btn btn--primary" type="button" onClick={() => void open()}>
                New worksheet
              </button>
            }
          >
            Write SQL and see rows from Kafka as they come in. Or press ▶ next to a table on the left.
          </Empty>
        )}
      </div>
    </div>
  );
}
