// The pages in the menu, in the order of the work.
import {
  Bell,
  CalendarClock,
  ClipboardCheck,
  Clock3,
  Database,
  Gauge,
  Import,
  ScrollText,
  SquareFunction,
  SquareTerminal,
  Table2,
  Users,
  Waves,
  Workflow,
  type LucideIcon,
} from "lucide-react";

export type NavGroup = "Explore" | "Build" | "Operate" | "Set up";
export interface NavItem {
  to: string;
  label: string;
  Icon: LucideIcon;
  group: NavGroup;
  admin?: true; // only admins see it
}

export const NAV: NavItem[] = [
  { to: "/worksheets", label: "Worksheets", Icon: SquareTerminal, group: "Explore" },
  { to: "/tables", label: "Tables", Icon: Table2, group: "Explore" },
  { to: "/history", label: "Query history", Icon: Clock3, group: "Explore" },
  { to: "/ingestion", label: "Ingestion", Icon: Import, group: "Build" },
  { to: "/jobs", label: "Streaming jobs", Icon: Workflow, group: "Build" },
  { to: "/batch", label: "Batch jobs", Icon: CalendarClock, group: "Build" },
  { to: "/functions", label: "Functions", Icon: SquareFunction, group: "Build" },
  { to: "/operations", label: "Operations", Icon: Gauge, group: "Operate" },
  { to: "/lake", label: "Lake", Icon: Waves, group: "Operate" },
  { to: "/reviews", label: "Reviews", Icon: ClipboardCheck, group: "Operate", admin: true },
  { to: "/audit", label: "Audit log", Icon: ScrollText, group: "Operate", admin: true },
  { to: "/connections", label: "Connections", Icon: Database, group: "Set up" },
  { to: "/people", label: "People", Icon: Users, group: "Set up", admin: true },
  { to: "/alert-channels", label: "Alert channels", Icon: Bell, group: "Set up", admin: true },
];
