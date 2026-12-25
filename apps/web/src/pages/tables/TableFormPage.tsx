import { ArrowLeft } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type StreamTable } from "../../api";
import { useMay } from "../../auth";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { TableForm } from "./TableForm";

/** Add a table, or change one. */
export function TableFormPage() {
  const { id } = useParams();
  const may = useMay();
  const { data, error, reload } = useLoad(api.tables);
  const [table, setTable] = useState<StreamTable>();
  useEffect(() => setTable(data?.find((one) => one.id === id)), [data, id]);
  const missing = id !== undefined && data !== null && !data.some((one) => one.id === id);
  return (
    <>
      <Link className="back" to="/tables">
        <ArrowLeft size={14} aria-hidden="true" />
        Tables
      </Link>
      <PageHeader title={id ? (table?.name ?? "Table") : "Add a table"} />
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {id && !data && !error && <Loading what="the table" />}
      {missing && (
        <Empty icon={ArrowLeft} title="This table does not exist">
          Somebody may have deleted it.
        </Empty>
      )}
      {table && !may.change(table) && (
        <p className="lead">This table belongs to the team {table.team}. Only its people can change it.</p>
      )}
      {(!id || table) && <TableForm table={table} readOnly={table && !may.change(table)} key={table?.id} />}
    </>
  );
}
