// The databases that a connection can be to.
export const KINDS = {
  mysql: { label: "MySQL", port: 3306, needs: "The user needs the rights REPLICATION SLAVE and REPLICATION CLIENT." },
  sqlserver: { label: "SQL Server", port: 1433, needs: "The database and each table need CDC turned on." },
} as const;
