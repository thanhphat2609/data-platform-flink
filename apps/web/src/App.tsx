import { lazy, Suspense, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider } from "./auth";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Sidebar } from "./components/Sidebar";
import { Loading, NotFound } from "./components/states";
import { HistoryPage } from "./pages/HistoryPage";
import { JobPage } from "./pages/jobs/JobPage";
import { JobsPage } from "./pages/jobs/JobsPage";
import { TableFormPage } from "./pages/tables/TableFormPage";
import { TablesPage } from "./pages/tables/TablesPage";

// These pages have the code editor, which is large: load it only when somebody opens one.
const JobFormPage = lazy(() => import("./pages/jobs/JobFormPage").then((module) => ({ default: module.JobFormPage })));
const WorksheetsPage = lazy(() =>
  import("./pages/worksheets/WorksheetsPage").then((module) => ({ default: module.WorksheetsPage })),
);

const RAIL = "dpf.rail";

function Shell() {
  const page = useLocation().pathname.split("/")[1];
  const [rail, setRail] = useState(() => localStorage.getItem(RAIL) === "1");
  const fold = (value: boolean) => {
    localStorage.setItem(RAIL, value ? "1" : "0");
    setRail(value);
  };
  return (
    <div className={rail ? "shell shell--rail" : "shell"}>
      <Sidebar rail={rail} onRail={fold} />
      <main className={page === "worksheets" ? "main main--full" : "main"}>
        <ErrorBoundary key={page}>
          <Suspense fallback={<Loading what="the page" />}>
            <Routes>
              <Route path="/" element={<Navigate to="/worksheets" replace />} />
              <Route path="/worksheets/:id?" element={<WorksheetsPage />} />
              <Route path="/tables" element={<TablesPage />} />
              <Route path="/tables/new" element={<TableFormPage />} />
              <Route path="/tables/:id" element={<TableFormPage />} />
              <Route path="/jobs" element={<JobsPage />} />
              <Route path="/jobs/new" element={<JobFormPage />} />
              <Route path="/jobs/:id" element={<JobPage />} />
              <Route path="/jobs/:id/edit" element={<JobFormPage />} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="*" element={<NotFound />} />
            </Routes>
          </Suspense>
        </ErrorBoundary>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Shell />
      </AuthProvider>
    </BrowserRouter>
  );
}
