// The pages in the menu, in the order of the work.
import { CalendarClock, Clock3, Database, SquareTerminal, Table2, Workflow, type LucideIcon } from "lucide-react";

export type NavGroup = "Explore" | "Build" | "Set up";
export interface NavItem {
  to: string;
  label: string;
  Icon: LucideIcon;
  group: NavGroup;
}

export const NAV: NavItem[] = [
  { to: "/worksheets", label: "Worksheets", Icon: SquareTerminal, group: "Explore" },
  { to: "/tables", label: "Tables", Icon: Table2, group: "Explore" },
  { to: "/history", label: "Query history", Icon: Clock3, group: "Explore" },
  { to: "/jobs", label: "Streaming jobs", Icon: Workflow, group: "Build" },
  { to: "/batch", label: "Batch jobs", Icon: CalendarClock, group: "Build" },
  { to: "/connections", label: "Connections", Icon: Database, group: "Set up" },
];
