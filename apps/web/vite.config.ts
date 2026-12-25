import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The development server and the preview of the built app both send /api to the API server.
const proxy = { "/api": process.env.DPF_API_URL ?? "http://localhost:8000" };

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
});
