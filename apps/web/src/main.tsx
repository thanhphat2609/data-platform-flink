import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { initTheme } from "./theme";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/shell.css";
import "./styles/controls.css";
import "./styles/content.css";
import "./styles/badges.css";
import "./styles/tabs.css";
import "./styles/states.css";
import "./styles/dialogs.css";
import "./styles/sign-in.css";
import "./styles/worksheets.css";
import "./styles/tables.css";
import "./styles/jobs.css";
import "./styles/batch.css";
import "./styles/charts.css";
import "./styles/operations.css";
import "./styles/trials.css";
import "./styles/functions.css";

initTheme();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
