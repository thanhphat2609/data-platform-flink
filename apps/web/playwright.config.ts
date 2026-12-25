import { defineConfig } from "@playwright/test";

// The tests use the running platform (make up): the real API, Flink and Kafka.
export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  expect: { timeout: 30_000 }, // Flink needs some seconds to start a query
  workers: 1, // the local cluster has few slots
  retries: 0,
  reporter: "list",
  use: {
    baseURL: process.env.DPF_WEB_URL ?? "http://localhost:8080",
    storageState: "test-results/.signed-in.json",
    screenshot: "only-on-failure",
  },
  globalSetup: "./e2e/setup.ts",
});
