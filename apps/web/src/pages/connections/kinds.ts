// The databases that a connection can be to.
export const KINDS = {
  mysql: { label: "MySQL", port: 3306 },
  sqlserver: { label: "SQL Server", port: 1433 },
} as const;
