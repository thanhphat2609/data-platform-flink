import type { Role } from "../../api";

export const ROLES: Record<Role, { label: string; may: string }> = {
  viewer: { label: "Viewer", may: "Looks at everything, and runs live queries" },
  editor: { label: "Editor", may: "Also makes tables and jobs, and changes those of the own team" },
  admin: { label: "Admin", may: "Looks after the platform: people, connections, reviews, and every team's jobs" },
};
