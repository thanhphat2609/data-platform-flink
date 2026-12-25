// The pages in the menu, in the order of the work.
import { Clock3, SquareTerminal, Table2, type LucideIcon } from "lucide-react";

export type NavGroup = "Explore";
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
];
