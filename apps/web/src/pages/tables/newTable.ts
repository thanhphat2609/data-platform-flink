import type { TableInput } from "../../api";

export const NEW_TABLE: TableInput = {
  name: "",
  description: "",
  lake: false,
  topic: null,
  connection_id: null,
  database_table: null,
  columns: [],
  time_column: null,
  late_seconds: 5,
  key_columns: [],
};

/** "Shop.Orders-v1" → "shop_orders_v1" */
export const asName = (text: string) =>
  text
    .toLowerCase()
    .replace(/^dbo\./, "")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^[^a-z]+|_+$/g, "")
    .slice(0, 63);
