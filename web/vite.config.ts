import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: {
    // The built page goes inside the Python package, so the wheel ships it (PLAN section 3).
    outDir: "../src/change_review/web_dist",
    emptyOutDir: true,
  },
  server: {
    // `just web` runs Vite on its own port; /api goes to the Python server (`just dev`, port 8765).
    proxy: {
      "/api": "http://127.0.0.1:8765",
    },
  },
});
